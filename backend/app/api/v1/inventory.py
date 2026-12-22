from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import Inventory, Location, Product, UserRole, User
from app.schemas.schemas import InventoryResponse, StockAdjustmentRequest
from app.services import audit_service
from app.services.inventory_service import InventoryService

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
    """Applies a manual stock adjustment and records an immutable StockMovement entry.

    Uses InventoryService (row lock, rejects a zero delta and stock below the reserved amount).
    """
    if not db.get(Location, adj.location_id):
        raise HTTPException(status_code=404, detail=f"Location {adj.location_id} not found")
    if not db.get(Product, adj.product_id):
        raise HTTPException(status_code=404, detail=f"Product {adj.product_id} not found")

    inventory = InventoryService.adjust_stock(
        db,
        location_id=adj.location_id,
        product_id=adj.product_id,
        quantity_delta=adj.quantity_delta,
        reason=f"manual_adjustment: {adj.reason}",
        current_user_id=current_user.id,
    )
    audit_service.record(
        db, current_user, "stock_adjusted", "inventory", inventory.id,
        f"Stock adjusted by {adj.quantity_delta:+d}",
        {"location_id": adj.location_id, "product_id": adj.product_id, "quantity_delta": adj.quantity_delta,
         "reason": adj.reason, "new_physical_quantity": inventory.physical_quantity})
    db.commit()

    return {"message": "Stock adjusted successfully", "new_physical_quantity": inventory.physical_quantity}
