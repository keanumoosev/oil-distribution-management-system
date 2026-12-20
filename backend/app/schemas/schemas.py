import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from typing import Annotated
from pydantic import BaseModel, EmailStr, ConfigDict, Field, StringConstraints
from app.models.models import UserRole


# --- TOKEN SCHEMAS ---
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: Optional[str] = None


# --- USER SCHEMAS ---
class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    role: UserRole = UserRole.EMPLOYEE
    is_active: bool = True


class UserCreate(UserBase):
    password: str


class UserResponse(UserBase):
    id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- LOCATION SCHEMAS ---
class LocationBase(BaseModel):
    name: str
    region: str
    address: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_active: bool = True


class LocationCreate(LocationBase):
    pass


class LocationResponse(LocationBase):
    id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- PRODUCT SCHEMAS ---
class ProductBase(BaseModel):
    sku: str
    name: str
    brand: str
    category: str
    viscosity_grade: Optional[str] = None
    package_type: Optional[str] = None
    unit_capacity: Decimal
    unit_of_measure: str = "L"
    base_price: Decimal
    is_active: bool = True


class ProductCreate(ProductBase):
    pass


class ProductResponse(ProductBase):
    id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- INVENTORY SCHEMAS ---
class InventoryResponse(BaseModel):
    id: uuid.UUID
    location_id: uuid.UUID
    product_id: uuid.UUID
    physical_quantity: int
    reserved_quantity: int
    available_quantity: int
    product: ProductResponse
    location: LocationResponse

    model_config = ConfigDict(from_attributes=True)


class StockAdjustmentRequest(BaseModel):
    location_id: uuid.UUID
    product_id: uuid.UUID
    quantity_delta: int = Field(..., description="Must not be 0. Positive for additions, negative for deductions")
    # Stored as "manual_adjustment: <reason>" in StockMovement.reason (String(50)), so at most 30 characters.
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]

from app.models.models import OrderStatus, DeliveryStatus

# --- CUSTOMER SCHEMAS ---
class CustomerBase(BaseModel):
    name: str
    phone: str
    address: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class CustomerCreate(CustomerBase):
    pass

class CustomerResponse(CustomerBase):
    id: uuid.UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- ORDER ITEM SCHEMAS ---
class OrderItemCreate(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(..., gt=0, description="Quantity must be greater than 0")

class OrderItemResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    quantity: int
    unit_price: Decimal
    product: ProductResponse
    model_config = ConfigDict(from_attributes=True)

# --- ORDER SCHEMAS ---
class OrderCreate(BaseModel):
    customer_id: uuid.UUID
    source_location_id: uuid.UUID
    items: List[OrderItemCreate] = Field(..., min_length=1, description="At least one item")

class OrderResponse(BaseModel):
    id: uuid.UUID
    order_number: str
    customer_id: uuid.UUID
    source_location_id: uuid.UUID
    created_by_id: uuid.UUID
    status: OrderStatus
    created_at: datetime
    updated_at: datetime
    items: List[OrderItemResponse]
    customer: CustomerResponse
    model_config = ConfigDict(from_attributes=True)