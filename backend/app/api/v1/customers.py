from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import Customer, User
from app.schemas.schemas import CustomerResponse, CustomerCreate

router = APIRouter()

@router.get("", response_model=List[CustomerResponse])
def list_customers(db: Session = Depends(deps.get_db), current_user: User = Depends(deps.get_current_user)):
    return db.query(Customer).all()

@router.post("", response_model=CustomerResponse)
def create_customer(customer_in: CustomerCreate, db: Session = Depends(deps.get_db), current_user: User = Depends(deps.get_current_user)):
    customer = Customer(**customer_in.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer