import uuid
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import User, UserRole, Order
from app.schemas.schemas import OrderCreate, OrderResponse
from app.services.order_service import OrderService

router = APIRouter()
order_service = OrderService()

@router.get("", response_model=List[OrderResponse])
def list_orders(db: Session = Depends(deps.get_db), current_user: User = Depends(deps.get_current_user)):
    return db.query(Order).all()
    
@router.post("", response_model=OrderResponse)
def create_draft_order(
    order_in: OrderCreate, 
    db: Session = Depends(deps.get_db), 
    current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.EMPLOYEE]))
):
    return order_service.create_draft_order(db, order_in, current_user)

@router.post("/{order_id}/confirm", response_model=OrderResponse)
def confirm_order(
    order_id: uuid.UUID,
    db: Session = Depends(deps.get_db), 
    current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.EMPLOYEE]))
):
    return order_service.confirm_order(db, order_id, current_user)

@router.post("/{order_id}/dispatch", response_model=OrderResponse)
def dispatch_order(
    order_id: uuid.UUID,
    db: Session = Depends(deps.get_db), 
    current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.EMPLOYEE]))
):
    return order_service.dispatch_order(db, order_id, current_user)

@router.post("/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(
    order_id: uuid.UUID,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.EMPLOYEE]))
):
    """Cancels a draft or confirmed order and releases any stock reservation."""
    return order_service.cancel_order(db, order_id, current_user)

@router.post("/{order_id}/deliver", response_model=OrderResponse)
def deliver_order(
    order_id: uuid.UUID,
    db: Session = Depends(deps.get_db), 
    current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.COURIER]))
):
    return order_service.deliver_order(db, order_id, current_user)