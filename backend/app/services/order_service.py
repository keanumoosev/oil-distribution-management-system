import uuid
import time
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.models import (
    Order, OrderItem, OrderStatus, Product, Inventory, 
    StockMovement, User, Delivery, DeliveryStatus
)

class OrderService:
    @staticmethod
    def generate_order_number() -> str:
        return f"ORD-{int(time.time())}-{str(uuid.uuid4())[:4].upper()}"

    def create_draft_order(self, db: Session, order_in, current_user: User) -> Order:
        order = Order(
            order_number=self.generate_order_number(),
            customer_id=order_in.customer_id,
            source_location_id=order_in.source_location_id,
            created_by_id=current_user.id,
            status=OrderStatus.DRAFT
        )
        db.add(order)
        db.flush()

        # Prevent duplicate products in the same order payload
        seen_products = set()

        for item_in in order_in.items:
            if item_in.product_id in seen_products:
                raise HTTPException(status_code=400, detail=f"Duplicate product {item_in.product_id} in order")
            seen_products.add(item_in.product_id)

            product = db.query(Product).filter(Product.id == item_in.product_id).first()
            if not product:
                raise HTTPException(status_code=404, detail=f"Product {item_in.product_id} not found")
            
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

        if order.status == OrderStatus.DISPATCHED or order.status == OrderStatus.DELIVERED:
            raise HTTPException(status_code=400, detail="Cannot cancel a dispatched or delivered order")

        if order.status == OrderStatus.CONFIRMED:
            # Release reservations
            for item in order.items:
                inventory = db.query(Inventory).filter_by(
                    location_id=order.source_location_id, product_id=item.product_id
                ).with_for_update().first()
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

