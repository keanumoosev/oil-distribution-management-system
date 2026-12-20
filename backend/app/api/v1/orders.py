import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import User, UserRole
from app.schemas.schemas import (
    OrderCreate, OrderResponse, OrderEventResponse, CourierChange, LoadCheck,
    HandoverOffer, HandoverResponse,
)
from app.services.order_service import OrderService

router = APIRouter()
order_service = OrderService()

ALL_ROLES = [UserRole.ADMIN, UserRole.EMPLOYEE, UserRole.COURIER]
STAFF = [UserRole.ADMIN, UserRole.EMPLOYEE]


@router.get("", response_model=List[OrderResponse])
def list_orders(
    courier_id: Optional[uuid.UUID] = None,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_user),
):
    """Staff see all orders (optionally filtered by courier); couriers see only their own."""
    return order_service.list_orders(db, current_user, courier_id)


@router.post("", response_model=OrderResponse)
def create_draft_order(
    order_in: OrderCreate,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_role(ALL_ROLES))
):
    """Couriers create orders for their own customers; the order inherits the customer's courier."""
    return order_service.create_draft_order(db, order_in, current_user)


# --- handovers (declared before /{order_id} routes) ---------------------------------

@router.get("/handovers", response_model=List[HandoverResponse])
def list_pending_handovers(db: Session = Depends(deps.get_db), current_user: User = Depends(deps.get_current_user)):
    """Pending handovers: couriers see offers to them, open offers, and their own offers; staff see all."""
    return order_service.list_pending_handovers(db, current_user)


@router.post("/handovers/{handover_id}/accept", response_model=OrderResponse)
def accept_handover(handover_id: uuid.UUID, db: Session = Depends(deps.get_db),
                    current_user: User = Depends(deps.get_current_user)):
    return order_service.accept_handover(db, handover_id, current_user)


@router.post("/handovers/{handover_id}/decline", response_model=HandoverResponse)
def decline_handover(handover_id: uuid.UUID, db: Session = Depends(deps.get_db),
                     current_user: User = Depends(deps.get_current_user)):
    return order_service.decline_handover(db, handover_id, current_user)


@router.post("/handovers/{handover_id}/withdraw", response_model=HandoverResponse)
def withdraw_handover(handover_id: uuid.UUID, db: Session = Depends(deps.get_db),
                      current_user: User = Depends(deps.get_current_user)):
    return order_service.withdraw_handover(db, handover_id, current_user)


# --- one order ------------------------------------------------------------------------

@router.post("/{order_id}/confirm", response_model=OrderResponse)
def confirm_order(order_id: uuid.UUID, db: Session = Depends(deps.get_db),
                  current_user: User = Depends(deps.require_role(ALL_ROLES))):
    return order_service.confirm_order(db, order_id, current_user)


@router.post("/{order_id}/dispatch", response_model=OrderResponse)
def dispatch_order(order_id: uuid.UUID, db: Session = Depends(deps.get_db),
                   current_user: User = Depends(deps.require_role(ALL_ROLES))):
    """The courier loads the goods at the warehouse: stock leaves the warehouse."""
    return order_service.dispatch_order(db, order_id, current_user)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(order_id: uuid.UUID, db: Session = Depends(deps.get_db),
                 current_user: User = Depends(deps.require_role(ALL_ROLES))):
    """Cancels a draft or confirmed order and releases any stock reservation."""
    return order_service.cancel_order(db, order_id, current_user)


@router.post("/{order_id}/deliver", response_model=OrderResponse)
def deliver_order(order_id: uuid.UUID, db: Session = Depends(deps.get_db),
                  current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.COURIER]))):
    return order_service.deliver_order(db, order_id, current_user)


@router.post("/{order_id}/check-load", response_model=OrderResponse)
def check_load(order_id: uuid.UUID, body: Optional[LoadCheck] = None, db: Session = Depends(deps.get_db),
               current_user: User = Depends(deps.require_role(STAFF))):
    """Warehouse worker records that they checked what the courier loaded."""
    return order_service.check_load(db, order_id, current_user, body.note if body else None)


@router.put("/{order_id}/courier", response_model=OrderResponse)
def change_courier(order_id: uuid.UUID, body: CourierChange, db: Session = Depends(deps.get_db),
                   current_user: User = Depends(deps.require_role([UserRole.ADMIN]))):
    """Admin override: move one order to another courier (logged)."""
    return order_service.change_courier(db, order_id, current_user, body.courier_id, body.note)


@router.post("/{order_id}/handover", response_model=HandoverResponse)
def offer_handover(order_id: uuid.UUID, body: HandoverOffer, db: Session = Depends(deps.get_db),
                   current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.COURIER]))):
    """A busy courier offers an order (not loaded yet) to a colleague, or to any courier."""
    return order_service.offer_handover(db, order_id, current_user, body.to_courier_id, body.note)


@router.get("/{order_id}/events", response_model=List[OrderEventResponse])
def list_order_events(order_id: uuid.UUID, db: Session = Depends(deps.get_db),
                      current_user: User = Depends(deps.get_current_user)):
    """Full history of an order: who did what and when."""
    return order_service.list_events(db, order_id, current_user)
