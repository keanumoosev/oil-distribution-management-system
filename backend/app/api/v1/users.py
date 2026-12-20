from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import User, UserRole
from app.schemas.schemas import CourierBrief

router = APIRouter()


@router.get("/couriers", response_model=List[CourierBrief])
def list_couriers(db: Session = Depends(deps.get_db), current_user: User = Depends(deps.get_current_user)):
    """Active couriers (id and name only): for assigning customers and handing over orders."""
    return (db.query(User).filter(User.role == UserRole.COURIER, User.is_active.is_(True))
            .order_by(User.full_name).all())
