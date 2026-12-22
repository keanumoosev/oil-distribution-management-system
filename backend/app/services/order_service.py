import uuid
import time
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.models import (
    Order, OrderItem, OrderStatus, Product, Inventory,
    StockMovement, User, UserRole, Delivery, DeliveryStatus, Customer, Location,
    OrderEvent, OrderHandover, HandoverStatus,
)
from app.services import audit_service

# Statuses that hold a stock reservation (set on confirm, released on cancel or dispatch).
RESERVED_STATUSES = {OrderStatus.CONFIRMED, OrderStatus.ALLOCATED}
CANCELLABLE_STATUSES = {OrderStatus.DRAFT} | RESERVED_STATUSES
# A courier can hand an order to a colleague only before the goods are loaded.
HANDOVER_STATUSES = {OrderStatus.DRAFT} | RESERVED_STATUSES

STAFF_ROLES = {UserRole.ADMIN, UserRole.EMPLOYEE}


def now() -> datetime:
    return datetime.now(timezone.utc)


def is_staff(user: User) -> bool:
    return user.role in STAFF_ROLES


def get_active_courier(db: Session, courier_id: uuid.UUID) -> User:
    courier = db.get(User, courier_id)
    if not courier or courier.role != UserRole.COURIER or not courier.is_active:
        raise HTTPException(status_code=400, detail=f"User {courier_id} is not an active courier")
    return courier


class OrderService:
    @staticmethod
    def generate_order_number() -> str:
        return f"ORD-{int(time.time())}-{str(uuid.uuid4())[:4].upper()}"

    # --- helpers -------------------------------------------------------------

    @staticmethod
    def _log(db: Session, order: Order, actor: Optional[User], action: str,
             from_status=None, to_status=None, note: Optional[str] = None) -> None:
        db.add(OrderEvent(
            order_id=order.id, actor_id=actor.id if actor else None, action=action,
            from_status=from_status, to_status=to_status if to_status is not None else order.status,
            note=note,
        ))
        audit_service.record(
            db, actor, f"order_{action}", "order", order.id,
            f"Order {order.order_number}: {action}",
            {"from_status": from_status, "to_status": to_status if to_status is not None else order.status,
             "note": note})

    @staticmethod
    def _get_order_locked(db: Session, order_id: uuid.UUID, user: User) -> Order:
        """Loads and locks an order. Couriers only see their own orders (others look like 404)."""
        order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
        if not order or (not is_staff(user) and order.courier_id != user.id):
            raise HTTPException(status_code=404, detail="Order not found")
        return order

    @staticmethod
    def _cancel_pending_handover(db: Session, order: Order, actor: User, reason: str) -> None:
        handover = db.query(OrderHandover).filter_by(
            order_id=order.id, status=HandoverStatus.PENDING).with_for_update().first()
        if handover:
            handover.status = HandoverStatus.CANCELLED
            handover.resolved_at, handover.resolved_by_id = now(), actor.id
            handover.note = (handover.note or "")[:200] + f" [auto-cancelled: {reason}]"

    @staticmethod
    def _set_courier(db: Session, order: Order, courier_id: Optional[uuid.UUID]) -> None:
        order.courier_id = courier_id
        delivery = db.query(Delivery).filter(Delivery.order_id == order.id).first()
        if delivery:
            delivery.courier_id = courier_id
            delivery.assigned_at = now() if courier_id else None

    # --- queries -------------------------------------------------------------

    def list_orders(self, db: Session, user: User, courier_id: Optional[uuid.UUID] = None):
        query = db.query(Order)
        if not is_staff(user):
            query = query.filter(Order.courier_id == user.id)
        elif courier_id:
            query = query.filter(Order.courier_id == courier_id)
        return query.order_by(Order.created_at.desc()).all()

    def list_events(self, db: Session, order_id: uuid.UUID, user: User):
        order = db.get(Order, order_id)
        if not order or (not is_staff(user) and order.courier_id != user.id):
            raise HTTPException(status_code=404, detail="Order not found")
        return db.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.created_at).all()

    # --- lifecycle -----------------------------------------------------------

    def create_draft_order(self, db: Session, order_in, current_user: User) -> Order:
        # Validate everything before writing anything, so a bad request never leaves a partial order.
        if not order_in.items:
            raise HTTPException(status_code=400, detail="Order must contain at least one item")
        customer = db.get(Customer, order_in.customer_id)
        if not customer:
            raise HTTPException(status_code=404, detail=f"Customer {order_in.customer_id} not found")
        if not db.get(Location, order_in.source_location_id):
            raise HTTPException(status_code=404, detail=f"Location {order_in.source_location_id} not found")

        # The order inherits the customer's courier. Couriers only order for their own customers;
        # only an admin may put the order on a different courier.
        courier_id = customer.courier_id
        override = getattr(order_in, "courier_id", None)
        if current_user.role == UserRole.COURIER:
            if customer.courier_id != current_user.id:
                raise HTTPException(status_code=403, detail="You can only create orders for your own customers")
            if override and override != current_user.id:
                raise HTTPException(status_code=403, detail="Only an admin can choose another courier")
        elif override and override != customer.courier_id:
            if current_user.role != UserRole.ADMIN:
                raise HTTPException(status_code=403, detail="Only an admin can choose another courier")
            courier_id = get_active_courier(db, override).id

        products = {}
        for item_in in order_in.items:
            if item_in.product_id in products:
                raise HTTPException(status_code=400, detail=f"Duplicate product {item_in.product_id} in order")
            product = db.get(Product, item_in.product_id)
            if not product:
                raise HTTPException(status_code=404, detail=f"Product {item_in.product_id} not found")
            products[item_in.product_id] = product

        order = Order(
            order_number=self.generate_order_number(),
            customer_id=customer.id,
            source_location_id=order_in.source_location_id,
            created_by_id=current_user.id,
            courier_id=courier_id,
            status=OrderStatus.DRAFT
        )
        db.add(order)
        db.flush()

        for item_in in order_in.items:
            product = products[item_in.product_id]
            db.add(OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=item_in.quantity,
                unit_price=product.base_price
            ))

        note = "courier chosen by admin" if courier_id != customer.courier_id else None
        self._log(db, order, current_user, "created", None, OrderStatus.DRAFT, note)
        db.commit()
        db.refresh(order)
        return order

    def confirm_order(self, db: Session, order_id: uuid.UUID, current_user: User) -> Order:
        # Lock the order row to prevent simultaneous confirmations
        order = self._get_order_locked(db, order_id, current_user)

        if order.status != OrderStatus.DRAFT:
            raise HTTPException(status_code=400, detail="Only DRAFT orders can be confirmed")

        for item in order.items:
            inventory = db.query(Inventory).filter_by(
                location_id=order.source_location_id, product_id=item.product_id
            ).with_for_update().first()

            if not inventory:
                raise HTTPException(status_code=400, detail=f"No inventory record for product {item.product.name}")

            if inventory.available_quantity < item.quantity:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {item.product.name}. Available: {inventory.available_quantity}, Required: {item.quantity}"
                )

            inventory.reserved_quantity += item.quantity

        order.status = OrderStatus.CONFIRMED

        db.add(Delivery(
            order_id=order.id, status=DeliveryStatus.PENDING, courier_id=order.courier_id,
            assigned_at=now() if order.courier_id else None,
        ))
        self._log(db, order, current_user, "confirmed", OrderStatus.DRAFT)
        db.commit()
        db.refresh(order)
        return order

    def dispatch_order(self, db: Session, order_id: uuid.UUID, current_user: User) -> Order:
        """Goods leave the warehouse (the courier loads them). Lock prevents double dispatch."""
        order = self._get_order_locked(db, order_id, current_user)

        if order.status != OrderStatus.CONFIRMED:
            raise HTTPException(status_code=400, detail="Only CONFIRMED orders can be dispatched")

        for item in order.items:
            inventory = db.query(Inventory).filter_by(
                location_id=order.source_location_id, product_id=item.product_id
            ).with_for_update().first()

            if not inventory or inventory.reserved_quantity < item.quantity:
                raise HTTPException(
                    status_code=409,
                    detail=f"Cannot dispatch {item.product.name}: inventory record is missing or inconsistent",
                )

            inventory.reserved_quantity -= item.quantity
            inventory.physical_quantity -= item.quantity

            db.add(StockMovement(
                location_id=order.source_location_id,
                product_id=item.product_id,
                quantity_delta=-item.quantity,
                reason="dispatch",
                reference_id=str(order.id),
                created_by_id=current_user.id
            ))

        delivery = db.query(Delivery).filter(Delivery.order_id == order.id).first()
        if delivery:
            delivery.status = DeliveryStatus.IN_TRANSIT
            delivery.dispatched_at = now()

        self._cancel_pending_handover(db, order, current_user, "order loaded")
        order.status = OrderStatus.DISPATCHED
        self._log(db, order, current_user, "dispatched", OrderStatus.CONFIRMED)
        db.commit()
        db.refresh(order)
        return order

    def cancel_order(self, db: Session, order_id: uuid.UUID, current_user: User) -> Order:
        order = self._get_order_locked(db, order_id, current_user)

        if order.status == OrderStatus.CANCELLED:
            raise HTTPException(status_code=400, detail="Order is already cancelled")
        if order.status not in CANCELLABLE_STATUSES:
            raise HTTPException(status_code=400, detail="Cannot cancel a dispatched or delivered order")

        previous = order.status
        if order.status in RESERVED_STATUSES:
            # Release reservations. A missing row or a too-small reservation means the stock data is
            # inconsistent: refuse (nothing is committed) instead of crashing or breaking the CHECK constraint.
            for item in order.items:
                inventory = db.query(Inventory).filter_by(
                    location_id=order.source_location_id, product_id=item.product_id
                ).with_for_update().first()
                if not inventory or inventory.reserved_quantity < item.quantity:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Cannot release reservation for {item.product.name}: inventory record is missing or inconsistent",
                    )
                inventory.reserved_quantity -= item.quantity

            delivery = db.query(Delivery).filter(Delivery.order_id == order.id).first()
            if delivery:
                delivery.status = DeliveryStatus.CANCELLED

        self._cancel_pending_handover(db, order, current_user, "order cancelled")
        order.status = OrderStatus.CANCELLED
        self._log(db, order, current_user, "cancelled", previous)
        db.commit()
        db.refresh(order)
        return order

    def deliver_order(self, db: Session, order_id: uuid.UUID, current_user: User) -> Order:
        order = self._get_order_locked(db, order_id, current_user)

        if order.status != OrderStatus.DISPATCHED:
            raise HTTPException(status_code=400, detail="Only DISPATCHED orders can be delivered")

        order.status = OrderStatus.DELIVERED

        delivery = db.query(Delivery).filter(Delivery.order_id == order.id).first()
        if delivery:
            delivery.status = DeliveryStatus.DELIVERED
            delivery.delivered_at = now()

        self._log(db, order, current_user, "delivered", OrderStatus.DISPATCHED)
        db.commit()
        db.refresh(order)
        return order

    # --- control by admin / warehouse ------------------------------------------

    def check_load(self, db: Session, order_id: uuid.UUID, current_user: User, note: Optional[str]) -> Order:
        """Warehouse worker confirms what the courier loaded (replaces the paper clipboard)."""
        order = self._get_order_locked(db, order_id, current_user)
        if order.status not in (OrderStatus.DISPATCHED, OrderStatus.DELIVERED):
            raise HTTPException(status_code=400, detail="Only loaded (dispatched) orders can be checked")
        self._log(db, order, current_user, "load_checked", order.status, order.status, note)
        db.commit()
        db.refresh(order)
        return order

    def change_courier(self, db: Session, order_id: uuid.UUID, current_user: User,
                       courier_id: uuid.UUID, note: Optional[str]) -> Order:
        """Admin override: put one order on another courier (logged)."""
        order = self._get_order_locked(db, order_id, current_user)
        if order.status in (OrderStatus.DELIVERED, OrderStatus.CANCELLED):
            raise HTTPException(status_code=400, detail="Cannot change the courier of a finished order")
        courier = get_active_courier(db, courier_id)
        if courier.id == order.courier_id:
            raise HTTPException(status_code=400, detail="Order already has this courier")
        self._cancel_pending_handover(db, order, current_user, "courier changed by admin")
        self._set_courier(db, order, courier.id)
        self._log(db, order, current_user, "courier_changed", order.status, order.status,
                  note or f"to {courier.full_name}")
        db.commit()
        db.refresh(order)
        return order

    # --- courier-to-courier handover ---------------------------------------------

    def offer_handover(self, db: Session, order_id: uuid.UUID, current_user: User,
                       to_courier_id: Optional[uuid.UUID], note: Optional[str]) -> OrderHandover:
        order = self._get_order_locked(db, order_id, current_user)
        if order.status not in HANDOVER_STATUSES:
            raise HTTPException(status_code=400, detail="Only orders that are not loaded yet can be handed over")
        if not order.courier_id:
            raise HTTPException(status_code=400, detail="Order has no courier to hand over from")
        if to_courier_id:
            target = get_active_courier(db, to_courier_id)
            if target.id == order.courier_id:
                raise HTTPException(status_code=400, detail="Cannot hand an order over to its own courier")
        if db.query(OrderHandover).filter_by(order_id=order.id, status=HandoverStatus.PENDING).first():
            raise HTTPException(status_code=409, detail="This order already has a pending handover")

        handover = OrderHandover(order_id=order.id, from_courier_id=order.courier_id,
                                 to_courier_id=to_courier_id, note=note)
        db.add(handover)
        self._log(db, order, current_user, "handover_offered", order.status, order.status,
                  note or ("open to any courier" if not to_courier_id else None))
        db.commit()
        db.refresh(handover)
        return handover

    def list_pending_handovers(self, db: Session, current_user: User):
        query = db.query(OrderHandover).filter(OrderHandover.status == HandoverStatus.PENDING)
        if not is_staff(current_user):
            query = query.filter(or_(
                OrderHandover.to_courier_id == current_user.id,
                OrderHandover.from_courier_id == current_user.id,
                (OrderHandover.to_courier_id.is_(None)),
            ))
        return query.order_by(OrderHandover.created_at).all()

    def _get_pending_handover(self, db: Session, handover_id: uuid.UUID) -> tuple[OrderHandover, Order]:
        handover = db.query(OrderHandover).filter_by(id=handover_id).with_for_update().first()
        if not handover:
            raise HTTPException(status_code=404, detail="Handover not found")
        order = db.query(Order).filter(Order.id == handover.order_id).with_for_update().first()
        if handover.status != HandoverStatus.PENDING:
            raise HTTPException(status_code=400, detail=f"Handover is already {handover.status}")
        return handover, order

    def accept_handover(self, db: Session, handover_id: uuid.UUID, current_user: User) -> Order:
        if current_user.role != UserRole.COURIER:
            raise HTTPException(status_code=403, detail="Only a courier can accept a handover")
        handover, order = self._get_pending_handover(db, handover_id)
        if handover.from_courier_id == current_user.id:
            raise HTTPException(status_code=400, detail="You cannot accept your own handover")
        if handover.to_courier_id and handover.to_courier_id != current_user.id:
            raise HTTPException(status_code=404, detail="Handover not found")
        if order.status not in HANDOVER_STATUSES or order.courier_id != handover.from_courier_id:
            raise HTTPException(status_code=409, detail="Order changed since the handover was offered")

        handover.status = HandoverStatus.ACCEPTED
        handover.resolved_at, handover.resolved_by_id = now(), current_user.id
        handover.to_courier_id = current_user.id
        self._set_courier(db, order, current_user.id)
        self._log(db, order, current_user, "handover_accepted", order.status, order.status)
        db.commit()
        db.refresh(order)
        return order

    def decline_handover(self, db: Session, handover_id: uuid.UUID, current_user: User) -> OrderHandover:
        handover, order = self._get_pending_handover(db, handover_id)
        if not handover.to_courier_id or handover.to_courier_id != current_user.id:
            raise HTTPException(status_code=403, detail="Only the courier it was offered to can decline it")
        handover.status = HandoverStatus.DECLINED
        handover.resolved_at, handover.resolved_by_id = now(), current_user.id
        self._log(db, order, current_user, "handover_declined", order.status, order.status)
        db.commit()
        db.refresh(handover)
        return handover

    def withdraw_handover(self, db: Session, handover_id: uuid.UUID, current_user: User) -> OrderHandover:
        handover, order = self._get_pending_handover(db, handover_id)
        if handover.from_courier_id != current_user.id and current_user.role != UserRole.ADMIN:
            raise HTTPException(status_code=403, detail="Only the offering courier or an admin can withdraw it")
        handover.status = HandoverStatus.CANCELLED
        handover.resolved_at, handover.resolved_by_id = now(), current_user.id
        self._log(db, order, current_user, "handover_withdrawn", order.status, order.status)
        db.commit()
        db.refresh(handover)
        return handover
