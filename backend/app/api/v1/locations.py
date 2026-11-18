from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import Location, UserRole, User
from app.schemas.schemas import LocationResponse, LocationCreate

router = APIRouter()


@router.get("", response_model=List[LocationResponse])
def list_locations(
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_user),
):
    """Lists active warehouse and operating locations."""
    return db.query(Location).filter(Location.is_active == True).all()


@router.post("", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
def create_location(
    loc_in: LocationCreate,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_role([UserRole.ADMIN])),
):
    """Creates a new warehouse or operating location (Admin only)."""
    location = Location(**loc_in.model_dump())
    db.add(location)
    db.commit()
    db.refresh(location)
    return location