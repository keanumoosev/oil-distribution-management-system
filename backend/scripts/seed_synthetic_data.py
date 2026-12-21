import os
import secrets
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from decimal import Decimal
from app.core.security import get_password_hash
from app.db.session import SessionLocal
from app.models.models import (
    Location,
    Product,
    User,
    UserRole,
    Customer,
    Inventory,
    StockMovement,
    CustomerCourierAssignment,
)

def hash_password(password: str) -> str:
    # Same bcrypt hashing as real accounts, so seed users can log in without a fallback.
    return get_password_hash(password)

def seed_password(env_name: str, generated: dict, email: str) -> str:
    """Password for a seed account: from the environment, else random (printed once at the end).

    No fixed password ever ends up in the code. For the test database set SEED_ADMIN_PASSWORD / SEED_COURIER_PASSWORD
    to what the tests expect (see CLAUDE.md). Never run this script on the production database: use create_admin.py.
    """
    password = os.environ.get(env_name)
    if not password:
        password = secrets.token_urlsafe(12)
        generated[email] = password
    return password


def seed_database():
    generated: dict = {}
    db = SessionLocal()
    try:
        print("Seeding locations...")
        baku = Location(
            name="Baku Central Warehouse",
            region="Baku",
            address="Babek Ave 45, Baku, Azerbaijan",
            latitude=40.3772,
            longitude=49.8920,
        )
        ganja = Location(
            name="Ganja Depot",
            region="Ganja",
            address="Atayev St 12, Ganja, Azerbaijan",
            latitude=40.6828,
            longitude=46.3606,
        )
        db.add_all([baku, ganja])
        db.flush()

        print("Seeding catalog from Excel structure...")
        raw_products = [
            # E-TEC Products (from image 1)
            ("ETEC-PAO-0W16-4L", "E-TEC PAO BLACK EDITION 0W16 Metal", "E-TEC", "Mühərrik Yağları", "0W16", "Metal", Decimal("4.0"), "L", Decimal("72.00")),
            ("ETEC-PAO-0W16-1L", "E-TEC PAO BLACK EDITION 0W16 Metal", "E-TEC", "Mühərrik Yağları", "0W16", "Metal", Decimal("1.0"), "L", Decimal("20.00")),
            ("ETEC-TEC-5W30-7L", "E-TEC TEC 5W30 Plastic", "E-TEC", "Mühərrik Yağları", "5W30", "Plastic", Decimal("7.0"), "L", Decimal("73.00")),
            ("ETEC-ATD-10W40-20L", "E-TEC ATD CI-4 10W40 Plastic", "E-TEC", "Mühərrik Yağları", "10W40", "Plastic", Decimal("20.0"), "L", Decimal("170.00")),
            ("ETEC-ATF-3-4L", "E-TEC ATF III G Qırmızı", "E-TEC", "Transmissiya Yağları", None, "Plastic", Decimal("4.0"), "L", Decimal("45.00")),
            ("ETEC-ANTI-GT13-1.5L", "E-TEC Concentrate GT-13/Hybrid Qırmızı", "E-TEC", "Antifreeze", None, "Plastic", Decimal("1.5"), "L", Decimal("11.00")),
            
            # MASTER Products (from image 2)
            ("MAST-20W50-1L", "Master 20W-50 SF/CC", "MASTER", "Mühərrik Yağları", "20W-50", "Plastic", Decimal("1.0"), "L", Decimal("4.00")),
            ("MAST-20W50-200L", "Master 20W-50 SF/CC", "MASTER", "Mühərrik Yağları", "20W-50", "Drum", Decimal("200.0"), "L", Decimal("660.00")),
            ("MAST-HYD-HLP46-200L", "Master Hydraulic HLP-46", "MASTER", "Hidravlik Yağları", None, "Drum", Decimal("200.0"), "L", Decimal("610.00")),
            ("MAST-SOLIDOL-15KG", "Master Solidol", "MASTER", "Sürtkü Yağları", None, "Bucket", Decimal("15.0"), "KG", Decimal("70.00")),
        ]

        products = []
        for sku, name, brand, cat, visc, pkg, cap, uom, price in raw_products:
            p = Product(
                sku=sku,
                name=name,
                brand=brand,
                category=cat,
                viscosity_grade=visc,
                package_type=pkg,
                unit_capacity=cap,
                unit_of_measure=uom,
                base_price=price,
            )
            products.append(p)
            db.add(p)
        db.flush()

        print("Seeding initial users...")
        admin_user = User(
            full_name="Admin Manager",
            email="admin@company.az",
            password_hash=hash_password(seed_password("SEED_ADMIN_PASSWORD", generated, "admin@company.az")),
            role=UserRole.ADMIN,
        )
        courier_user = User(
            full_name="Samir Courier",
            email="samir@courier.az",
            password_hash=hash_password(seed_password("SEED_COURIER_PASSWORD", generated, "samir@courier.az")),
            role=UserRole.COURIER,
        )
        db.add_all([admin_user, courier_user])
        db.flush()

        print("Seeding customer...")
        customer = Customer(
            name="Autolux Repair Shop",
            phone="+994501234567",
            address="Sumqayit Highway Km 12",
            latitude=40.4500,
            longitude=49.7500,
            courier_id=courier_user.id,
        )
        db.add(customer)
        db.flush()
        db.add(CustomerCourierAssignment(customer_id=customer.id, courier_id=courier_user.id,
                                         assigned_by_id=admin_user.id, note="seed"))

        print("Seeding inventory stock & recording stock movements...")
        for product in products:
            # Baku warehouse inventory
            inv = Inventory(
                location_id=baku.id,
                product_id=product.id,
                physical_quantity=50,
                reserved_quantity=0,
            )
            movement = StockMovement(
                location_id=baku.id,
                product_id=product.id,
                quantity_delta=50,
                reason="opening_stock",
                created_by_id=admin_user.id,
            )
            db.add(inv)
            db.add(movement)

        db.commit()
        print("Database seeded successfully!")
        for email, password in generated.items():
            print(f"Generated login (shown once): {email} / {password}")

    except Exception as e:
        db.rollback()
        print(f"Error seeding database: {e}")
        raise
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()