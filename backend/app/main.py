from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.request_log import AuditRequestMiddleware
from app.api.v1 import auth, products, locations, inventory, customers, orders, users, audit_log

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url="/api/v1/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(AuditRequestMiddleware)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(products.router, prefix="/api/v1/products", tags=["Products"])
app.include_router(locations.router, prefix="/api/v1/locations", tags=["Locations"])
app.include_router(inventory.router, prefix="/api/v1/inventory", tags=["Inventory"])
app.include_router(customers.router, prefix="/api/v1/customers", tags=["Customers"])  # NEW
app.include_router(orders.router, prefix="/api/v1/orders", tags=["Orders"])
app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}

@app.get("/")
def root():
    return {"message": "Engine Oil Logistics API is running", "docs": "/docs"}
app.include_router(audit_log.router, prefix="/api/v1/audit-log", tags=["Audit log"])
