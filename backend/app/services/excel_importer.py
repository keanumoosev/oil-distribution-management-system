import re
import pandas as pd
from decimal import Decimal
from typing import Dict, List, Any, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.models import Product, Location, Inventory, StockMovement


class ExcelImporterService:
    @staticmethod
    def clean_price(val: Any) -> Optional[Decimal]:
        """Extracts numeric price from string like '72 AZN' or '4.50 AZN'."""
        if pd.isna(val) or val is None:
            return None
        s = str(val).upper().replace("AZN", "").strip().replace(",", ".")
        try:
            return Decimal(s)
        except Exception:
            return None

    @staticmethod
    def parse_capacity_and_uom(size_str: Any) -> Tuple[Decimal, str]:
        """Parses '4L', '200 litr', '15 kg', '0.5L' into (capacity, unit_of_measure)."""
        if pd.isna(size_str) or not size_str:
            return Decimal("1.0"), "L"
        
        s = str(size_str).strip().lower()
        
        # Check KG first
        kg_match = re.search(r"([\d\.]+)\s*(kg|kilo)", s)
        if kg_match:
            return Decimal(kg_match.group(1)), "KG"
        
        # Check Liters
        liter_match = re.search(r"([\d\.]+)\s*(l|litr|liters|ml)", s)
        if liter_match:
            val = float(liter_match.group(1))
            if "ml" in s and val > 10:  # e.g., 500 ml = 0.5 L
                val = val / 1000.0
            return Decimal(str(val)), "L"
            
        return Decimal("1.0"), "L"

    @staticmethod
    def generate_sku(brand: str, product_name: str, capacity: Decimal, uom: str) -> str:
        """Generates a clean deterministic SKU identifier."""
        clean_brand = re.sub(r"[^A-Z0-9]", "", brand.upper())[:4]
        # Extract viscosity or key words if available
        visc_match = re.search(r"(\d+W-?\d+|\bSAE-\d+|\bATF-[I|V|2|3]+)", product_name.upper())
        token = visc_match.group(1).replace("-", "") if visc_match else "GENERIC"
        cap_str = f"{capacity}{uom}".replace(".", "_")
        
        # Hash suffix based on name to keep SKU unique for different variants of same size
        name_hash = hex(abs(hash(product_name)))[2:6].upper()
        
        return f"{clean_brand}-{token}-{cap_str}-{name_hash}"

    def parse_workbook(self, file_path: str, brand_name: str) -> Dict[str, Any]:
        """Parses an Excel price list workbook into structured product dictionary."""
        # Read Excel without headers to inspect free-form layout
        df = pd.read_excel(file_path, header=None)
        
        parsed_records: List[Dict[str, Any]] = []
        warnings: List[str] = []
        errors: List[str] = []
        
        current_category = "General"

        for idx, row in df.iterrows():
            row_vals = [str(v).strip() for v in row.values if not pd.isna(v) and str(v).strip() != ""]
            
            if not row_vals:
                continue
                
            first_cell = str(row.iloc[0]).strip() if not pd.isna(row.iloc[0]) else ""
            
            # Detect Category Header Lines (e.g., Mühərrik Yağları, Transmissiya Yağları)
            if len(row_vals) == 1 and not any(char.isdigit() for char in first_cell):
                current_category = first_cell
                continue

            # Skip main headers or empty decorative rows
            if "Price List" in first_cell or "GERMANY" in first_cell or "MASTER" in first_cell:
                continue

            # Product record evaluation (expecting Name, Size, Price in row)
            # Find price entry (usually contains AZN or is numeric at the end)
            price = None
            price_col_idx = None
            for col_i in reversed(range(len(row))):
                val = row.iloc[col_i]
                p = self.clean_price(val)
                if p is not None:
                    price = p
                    price_col_idx = col_i
                    break

            if price is None:
                continue  # Row does not contain valid price entry

            # Find size entry (e.g., 4L, 200 litr)
            size_str = "1L"
            size_col_idx = None
            for col_i in range(1, price_col_idx):
                val = str(row.iloc[col_i]).strip()
                if re.search(r"\d+\s*(l|litr|kg|ml)", val, re.IGNORECASE):
                    size_str = val
                    size_col_idx = col_i
                    break

            # Product Name is formed by text columns before size
            name_parts = []
            max_col = size_col_idx if size_col_idx is not None else price_col_idx
            for col_i in range(0, max_col):
                v = str(row.iloc[col_i]).strip()
                if v and v.lower() != "nan":
                    name_parts.append(v)
            
            product_name = " ".join(name_parts)
            if not product_name:
                warnings.append(f"Row {idx + 1}: Could not determine product name. Skipped.")
                continue

            capacity, uom = self.parse_capacity_and_uom(size_str)
            
            # Extract viscosity if present
            visc_match = re.search(r"(\b\d+W-?\d+\b)", product_name, re.IGNORECASE)
            viscosity = visc_match.group(1) if visc_match else None
            
            # Packaging detection
            package_type = "Plastic"
            if "Metal" in product_name:
                package_type = "Metal"
            elif "200" in size_str or "Drum" in product_name:
                package_type = "Drum"

            sku = self.generate_sku(brand_name, product_name, capacity, uom)

            parsed_records.append({
                "sku": sku,
                "name": product_name,
                "brand": brand_name,
                "category": current_category,
                "viscosity_grade": viscosity,
                "package_type": package_type,
                "unit_capacity": capacity,
                "unit_of_measure": uom,
                "base_price": price,
                "row_number": idx + 1
            })

        return {
            "total_rows_scanned": len(df),
            "parsed_records": parsed_records,
            "warnings": warnings,
            "errors": errors
        }

    def commit_import(
        self,
        db: Session,
        parsed_records: List[Dict[str, Any]],
        location_id: Optional[str] = None,
        initial_stock: int = 0
    ) -> Dict[str, int]:
        """Commits parsed product records into the database with optional initial inventory."""
        accepted_count = 0
        updated_count = 0

        target_location = None
        if location_id:
            target_location = db.query(Location).filter_by(id=location_id).first()

        for rec in parsed_records:
            existing = db.query(Product).filter_by(sku=rec["sku"]).first()
            if existing:
                # Update existing product price
                existing.base_price = rec["base_price"]
                existing.name = rec["name"]
                updated_count += 1
                product_obj = existing
            else:
                product_obj = Product(
                    sku=rec["sku"],
                    name=rec["name"],
                    brand=rec["brand"],
                    category=rec["category"],
                    viscosity_grade=rec["viscosity_grade"],
                    package_type=rec["package_type"],
                    unit_capacity=rec["unit_capacity"],
                    unit_of_measure=rec["unit_of_measure"],
                    base_price=rec["base_price"],
                )
                db.add(product_obj)
                db.flush()
                accepted_count += 1

            # If location provided and initial_stock specified, add inventory record
            if target_location and initial_stock > 0:
                inv = db.query(Inventory).filter_by(
                    location_id=target_location.id, product_id=product_obj.id
                ).first()
                if not inv:
                    inv = Inventory(
                        location_id=target_location.id,
                        product_id=product_obj.id,
                        physical_quantity=initial_stock,
                        reserved_quantity=0,
                    )
                    movement = StockMovement(
                        location_id=target_location.id,
                        product_id=product_obj.id,
                        quantity_delta=initial_stock,
                        reason="opening_stock_excel_import",
                        reference_id=f"EXCEL-{rec['sku']}",
                    )
                    db.add(inv)
                    db.add(movement)

        db.commit()
        return {"created": accepted_count, "updated": updated_count}