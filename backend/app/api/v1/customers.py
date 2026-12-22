import uuid
from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import Customer, CustomerCourierAssignment, Order, User, UserRole
from app.schemas.schemas import (
    CustomerResponse, CustomerCreate, CustomerUpdate, CourierChange, CustomerAssignmentResponse,
)
from app.services import audit_service
from app.services.order_service import get_active_courier, is_staff

router = APIRouter()


@router.get("", response_model=List[CustomerResponse])
def list_customers(db: Session = Depends(deps.get_db), current_user: User = Depends(deps.get_current_user)):
    """Staff see all customers; couriers see only their own."""
    query = db.query(Customer)
    if not is_staff(current_user):
        query = query.filter(Customer.courier_id == current_user.id)
    return query.order_by(Customer.name).all()


@router.post("", response_model=CustomerResponse)
def create_customer(
    customer_in: CustomerCreate,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_user),
):
    """Couriers add their own customers; admin/employee must name the courier."""
    if current_user.role == UserRole.COURIER:
        if customer_in.courier_id and customer_in.courier_id != current_user.id:
            raise HTTPException(status_code=403, detail="Couriers can only add customers for themselves")
        courier_id = current_user.id
    else:
        if not customer_in.courier_id:
            raise HTTPException(status_code=422, detail="courier_id is required: every customer has a courier")
        courier_id = get_active_courier(db, customer_in.courier_id).id

    customer = Customer(**customer_in.model_dump(exclude={"courier_id"}), courier_id=courier_id)
    db.add(customer)
    db.flush()
    db.add(CustomerCourierAssignment(customer_id=customer.id, courier_id=courier_id,
                                     assigned_by_id=current_user.id, note="created"))
    audit_service.record(
        db, current_user, "customer_created", "customer", customer.id, f"Customer created: {customer.name}",
        {"name": customer.name, "phone": customer.phone, "address": customer.address, "courier_id": courier_id})
    db.commit()
    db.refresh(customer)
    return customer


def _get_visible_customer(db: Session, customer_id: uuid.UUID, user: User) -> Customer:
    """A courier only sees their own customers: someone else's customer answers 404, like a missing one."""
    customer = db.query(Customer).filter(Customer.id == customer_id).with_for_update().first()
    if not customer or (not is_staff(user) and customer.courier_id != user.id):
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: uuid.UUID,
    body: CustomerUpdate,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_user),
):
    """Edit name, phone, address or map position. Staff: any customer. Courier: only their own."""
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Send at least one field to change")
    for field in ("name", "phone", "address"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be empty")
    customer = _get_visible_customer(db, customer_id, current_user)
    changed = audit_service.diff(customer, changes)
    for field, value in changes.items():
        setattr(customer, field, value)
    if changed:
        audit_service.record(
            db, current_user, "customer_updated", "customer", customer.id,
            f"Customer updated: {customer.name} ({', '.join(changed)})", changed)
    db.commit()
    db.refresh(customer)
    return customer


@router.delete("/{customer_id}", status_code=204)
def delete_customer(
    customer_id: uuid.UUID,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.COURIER])),
):
    """Admin or the owning courier may delete a customer who has NO orders (for example one typed by mistake).
    A customer with orders is kept, because the order history must stay intact."""
    customer = _get_visible_customer(db, customer_id, current_user)
    order_count = db.query(Order).filter(Order.customer_id == customer.id).count()
    if order_count:
        raise HTTPException(status_code=409,
                            detail=f"Customer has {order_count} order(s) and cannot be deleted")
    db.query(CustomerCourierAssignment).filter_by(customer_id=customer.id).delete()
    audit_service.record(
        db, current_user, "customer_deleted", "customer", customer.id, f"Customer deleted: {customer.name}",
        {"name": customer.name, "phone": customer.phone, "address": customer.address,
         "courier_id": customer.courier_id})
    db.delete(customer)
    db.commit()
    return Response(status_code=204)


@router.put("/{customer_id}/courier", response_model=CustomerResponse)
def reassign_customer(
    customer_id: uuid.UUID,
    body: CourierChange,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_role([UserRole.ADMIN])),
):
    """Admin only: move a customer to another courier. Open orders stay with their current courier."""
    customer = db.query(Customer).filter(Customer.id == customer_id).with_for_update().first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    courier = get_active_courier(db, body.courier_id)
    if courier.id == customer.courier_id:
        raise HTTPException(status_code=400, detail="Customer already has this courier")

    db.query(CustomerCourierAssignment).filter_by(customer_id=customer.id, ended_at=None).update(
        {"ended_at": datetime.now(timezone.utc)})
    db.add(CustomerCourierAssignment(customer_id=customer.id, courier_id=courier.id,
                                     assigned_by_id=current_user.id, note=body.note))
    audit_service.record(
        db, current_user, "customer_reassigned", "customer", customer.id,
        f"Customer {customer.name} moved to courier {courier.email}",
        {"courier_id": {"old": customer.courier_id, "new": courier.id}, "note": body.note})
    customer.courier_id = courier.id
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/{customer_id}/history", response_model=List[CustomerAssignmentResponse])
def customer_courier_history(
    customer_id: uuid.UUID,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.EMPLOYEE])),
):
    """Every courier this customer has had, oldest first."""
    if not db.get(Customer, customer_id):
        raise HTTPException(status_code=404, detail="Customer not found")
    return (db.query(CustomerCourierAssignment).filter_by(customer_id=customer_id)
            .order_by(CustomerCourierAssignment.assigned_at).all())
