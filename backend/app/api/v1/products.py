from typing import List, Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session

from app.api import deps
from app.models.models import Product, UserRole, User
from app.schemas.schemas import ProductResponse, ProductCreate
from app.services import audit_service

router = APIRouter()


@router.get("", response_model=List[ProductResponse])
def list_products(
    db: Session = Depends(deps.get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=100),
    search: Optional[str] = None,
    brand: Optional[str] = None,
    category: Optional[str] = None,
    current_user: User = Depends(deps.get_current_user),
):
    """Lists sellable products (login required) with optional search and brand/category filtering."""
    query = db.query(Product).filter(Product.is_active == True)

    if search:
        query = query.filter(Product.name.ilike(f"%{search}%") | Product.sku.ilike(f"%{search}%"))
    if brand:
        query = query.filter(Product.brand.ilike(brand))
    if category:
        query = query.filter(Product.category.ilike(category))

    return query.offset(skip).limit(limit).all()


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    product_in: ProductCreate,
    db: Session = Depends(deps.get_db),
    current_user: User = Depends(deps.require_role([UserRole.ADMIN, UserRole.EMPLOYEE])),
):
    """Creates a new sellable product SKU (Admin/Employee only)."""
    existing = db.query(Product).filter(Product.sku == product_in.sku).first()
    if existing:
        raise HTTPException(status_code=400, detail="Product with this SKU already exists")

    product = Product(**product_in.model_dump())
    db.add(product)
    db.flush()
    audit_service.record(
        db, current_user, "product_created", "product", product.id,
        f"Product created: {product.sku}", product_in.model_dump())
    db.commit()
    db.refresh(product)
    return product