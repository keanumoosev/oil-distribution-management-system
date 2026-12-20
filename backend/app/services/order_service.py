import uuid
import time
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.models import (
    Order, OrderItem, OrderStatus, Product, Inventory, 
    StockMovement, User, Delivery, DeliveryStatus, Customer, Location
)

# Statuses that hold a stock reservation (set on confirm, released on cancel or dispatch).
RESERVED_STATUSES = {OrderStatus.CONFIRMED, OrderStatus.ALLOCATED}
CANCELLABLE_STATUSES = {OrderStatus.DRAFT} | RESERVED_STATUSES

class OrderService:
    @staticmethod
    def generate_order_number() -> str:
        return f"ORD-{int(time.time())}-{str(uuid.uuid4())[:4].upper()}"

    def create_draft_order(self, db: Session, order_in, current_user: User) -> Order:
        # Validate everything before writing anything, so a bad request never leaves a partial order.
        if not order_in.items:
            raise HTTPException(status_code=400, detail="Order must contain at least one item")
        if not db.get(Customer, order_in.customer_id):
            raise HTTPException(status_code=404, detail=f"Customer {order_in.customer_id} not found")
        if not db.get(Location, order_in.source_location_id):
            raise HTTPException(status_code=404, detail=f"Location {order_in.source_location_id} not found")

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
            customer_id=order_in.customer_id,
            source_location_id=order_in.source_location_id,
            created_by_id=current_user.id,
            status=OrderStatus.DRAFT
        )
        db.add(order)
        db.flush()

        for item_in in order_in.items:
            product = products[item_in.product_id]
            order_item = OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=item_in.quantity,
                unit_price=product.base_price
            )
            db.add(order_item)
            
        db.commit()
        db.refresh(order)
        return order

    def confirm_order(self, db: Session, order_id: uuid.UUID, current_user: User) -> Order:
        # Lock the order row to prevent simultaneous confirmations
        order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        if order.status != OrderStatus.DRAFT:
            raise HTTPException(status_code=400, detail="Only DRAFT orders can be confirmed")

        for item in order.items:
            inventory = db.query(Inventory).filter_by(
                location_id=order.source_location_id, product_id=item.product_id
            ).with_for_update().first()

            if not inventory:
                raise HTTPException(status_code=400, detail=f"No inventory record for product {item.product.name}")

            if inventory.available_quantity < item.quantity:
                # Removed Admin bypass! Strict enforcement.
                raise HTTPException(
                    status_code=400, 
                    detail=f"Insufficient stock for {item.product.name}. Available: {inventory.available_quantity}, Required: {item.quantity}"
                )
            
            inventory.reserved_quantity += item.quantity

        order.status = OrderStatus.CONFIRMED
        
        delivery = Delivery(order_id=order.id, status=DeliveryStatus.PENDING)
        db.add(delivery)

        db.commit()
        db.refresh(order)
        return order

    def dispatch_order(self, db: Session, order_id: uuid.UUID, current_user: User) -> Order:
        # Lock the order row! This prevents double-dispatch.
        order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        if order.status != OrderStatus.CONFIRMED:
            raise HTTPException(status_code=400, detail="Only CONFIRMED orders can be dispatched")

        for item in order.items:
            inventory = db.query(Inventory).filter_by(
                location_id=order.source_location_id, product_id=item.product_id
            ).with_for_update().first()

            if not inventory:
                raise HTTPException(status_code=500, detail=f"Missing inventory for {item.product.name} during dispatch")

            # Database check constraints will also catch if physical goes negative
            inventory.reserved_quantity -= item.quantity
            inventory.physical_quantity -= item.quantity

            movement = StockMovement(
                location_id=order.source_location_id,
                product_id=item.product_id,
                quantity_delta=-item.quantity,
                reason="dispatch",
                reference_id=str(order.id),
                created_by_id=current_user.id
            )
            db.add(movement)

        # Update the delivery status as well
        delivery = db.query(Delivery).filter(Delivery.order_id == order.id).first()
        if delivery:
            delivery.status = DeliveryStatus.IN_TRANSIT

        order.status = OrderStatus.DISPATCHED
        db.commit()
        db.refresh(order)
        return order

    def cancel_order(self, db: Session, order_id: uuid.UUID, current_user: User) -> Order:
        order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        if order.status == OrderStatus.CANCELLED:
            raise HTTPException(status_code=400, detail="Order is already cancelled")
        if order.status not in CANCELLABLE_STATUSES:
            raise HTTPException(status_code=400, detail="Cannot cancel a dispatched or delivered order")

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

        order.status = OrderStatus.CANCELLED
        db.commit()
        db.refresh(order)
        return order

    def deliver_order(self, db: Session, order_id: uuid.UUID, current_user: User) -> Order:
        order = db.query(Order).filter(Order.id == order_id).with_for_update().first()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")

        if order.status != OrderStatus.DISPATCHED:
            raise HTTPException(status_code=400, detail="Only DISPATCHED orders can be delivered")

        order.status = OrderStatus.DELIVERED
        
        delivery = db.query(Delivery).filter(Delivery.order_id == order.id).first()
        if delivery:
            delivery.status = DeliveryStatus.DELIVERED

        db.commit()
        db.refresh(order)
        return order

