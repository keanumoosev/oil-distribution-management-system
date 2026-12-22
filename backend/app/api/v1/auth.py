from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api import deps
from app.core import security
from app.models.models import User
from app.schemas.schemas import Token, UserResponse
from app.services import audit_service

router = APIRouter()


@router.post("/login", response_model=Token)
def login_for_access_token(
    db: Session = Depends(deps.get_db),
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    """OAuth2 compatible token login, getting an access token for future requests."""
    user = db.query(User).filter(User.email == form_data.username).first()

    # Only bcrypt hashes are accepted; legacy SHA-256 seed hashes must be
    # converted with scripts/rehash_seed_users.py.
    if not user or not security.verify_password(form_data.password, user.password_hash):
        # Only the typed e-mail is stored, never the password.
        typed_email = form_data.username[:255]
        audit_service.record(
            db, None, "login_failed", "user", user.id if user else None,
            f"Failed login for {typed_email}", actor_email=typed_email)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    audit_service.record(db, user, "login", "user", user.id, f"Login: {user.email}")
    db.commit()
    access_token = security.create_access_token(subject=str(user.id))
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
def read_current_user(
    current_user: User = Depends(deps.get_current_user),
):
    """Returns the profile of the currently authenticated user."""
    return current_user