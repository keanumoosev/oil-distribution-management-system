from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import Inventory, StockMovement, UserRole, User
from app.schemas.schemas import InventoryResponse, StockAdjustmentRequest

router = APIRouter()


@router.get("", response_model=List[InventoryResponse])
def list_inventory(
    location_id: Optional[uuid.UUID] = None,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.get_current_user),
):
    """Lists stock quantities across locations with computed available quantities."""
    query = db.query(Inventory)
    if location_id:
        query = query.filter(Inventory.location_id == location_id)
    return query.all()


@router.post("/adjust", status_code=status.HTTP_200_OK)
def adjust_stock(
    adj: StockAdjustmentRequest,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.EMPLOYEE])),
):
    """Applies a manual stock adjustment and records an immutable StockMovement entry."""
    inventory = db.query(Inventory).filter_by(
        location_id=adj.location_id, product_id=adj.product_id
    ).first()

    if not inventory:
        inventory = Inventory(
            location_id=adj.location_id,
            product_id=adj.product_id,
            physical_quantity=0,
            reserved_quantity=0,
        )
        db.add(inventory)

    inventory.physical_quantity += adj.quantity_delta

    movement = StockMovement(
        location_id=adj.location_id,
        product_id=adj.product_id,
        quantity_delta=adj.quantity_delta,
        reason=f"manual_adjustment: {adj.reason}",
        created_by_id=current_user.id,
    )
    db.add(movement)
    db.commit()

    return {"message": "Stock adjusted successfully", "new_physical_quantity": inventory.physical_quantity}