import uuid
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models.models import Inventory, StockMovement, User

class InventoryService:
    @staticmethod
    def adjust_stock(
        db: Session, 
        location_id: uuid.UUID, 
        product_id: uuid.UUID, 
        quantity_delta: int, 
        reason: str, 
        current_user_id: uuid.UUID,
        reference_id: str = None
    ) -> Inventory:
        """Safely adjusts physical stock with row locking."""
        if quantity_delta == 0:
            raise HTTPException(status_code=400, detail="Quantity delta cannot be zero")

        inventory = db.query(Inventory).filter_by(
            location_id=location_id, product_id=product_id
        ).with_for_update().first()

        if not inventory:
            if quantity_delta < 0:
                raise HTTPException(status_code=400, detail="Cannot deduct from non-existent inventory")
            # Create if it doesn't exist and we are adding stock
            inventory = Inventory(
                location_id=location_id,
                product_id=product_id,
                physical_quantity=0,
                reserved_quantity=0,
            )
            db.add(inventory)
            db.flush()

        # Application-level check (Database constraints will also catch this)
        if inventory.physical_quantity + quantity_delta < inventory.reserved_quantity:
             raise HTTPException(status_code=400, detail="Stock adjustment would drop physical stock below reserved stock.")

        inventory.physical_quantity += quantity_delta

        movement = StockMovement(
            location_id=location_id,
            product_id=product_id,
            quantity_delta=quantity_delta,
            reason=reason,
            reference_id=reference_id,
            created_by_id=current_user_id,
        )
        db.add(movement)
        
        return inventory