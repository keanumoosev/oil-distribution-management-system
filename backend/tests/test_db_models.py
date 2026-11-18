import pytest
from decimal import Decimal
from app.db.session import SessionLocal
from app.models.models import Location, Product, Inventory, User, UserRole

def test_inventory_available_quantity_calculation():
    """Verify that available_quantity dynamically calculates physical - reserved stock."""
    inv = Inventory(physical_quantity=10, reserved_quantity=3)
    assert inv.available_quantity == 7

def test_database_product_creation(tmp_path):
    """Verify writing and reading a product record from the live database."""
    db = SessionLocal()
    try:
        product = Product(
            sku="TEST-SKU-1",
            name="Test Engine Oil 5W30",
            brand="TestBrand",
            category="Mühərrik Yağları",
            viscosity_grade="5W30",
            package_type="Plastic",
            unit_capacity=Decimal("5.0"),
            unit_of_measure="L",
            base_price=Decimal("45.00"),
        )
        db.add(product)
        db.commit()

        retrieved = db.query(Product).filter_by(sku="TEST-SKU-1").first()
        assert retrieved is not None
        assert retrieved.unit_capacity == Decimal("5.0")
        assert retrieved.base_price == Decimal("45.00")

        # Cleanup
        db.delete(retrieved)
        db.commit()
    finally:
        db.close()