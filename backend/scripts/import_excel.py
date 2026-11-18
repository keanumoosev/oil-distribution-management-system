import sys
import argparse
from pathlib import Path

# Add backend to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app.db.session import SessionLocal
from app.services.excel_importer import ExcelImporterService
from app.models.models import Location


def main():
    parser = argparse.ArgumentParser(description="Import engine oil products from Excel price lists.")
    parser.add_argument("--file", type=str, required=True, help="Path to Excel file")
    parser.add_argument("--brand", type=str, required=True, help="Brand name (e.g. E-TEC, MASTER)")
    parser.add_argument("--commit", action="store_true", help="Commit changes to database (default: dry-run)")
    parser.add_argument("--stock", type=int, default=0, help="Initial stock quantity per product")

    args = parser.parse_args()

    file_path = Path(args.file)
    if not file_path.exists():
        print(f"Error: File not found at {file_path}")
        sys.exit(1)

    importer = ExcelImporterService()
    print(f"--- Parsing Workbook: {file_path.name} (Brand: {args.brand}) ---")
    
    report = importer.parse_workbook(str(file_path), args.brand)

    print(f"Scanned Rows: {report['total_rows_scanned']}")
    print(f"Parsed Products Found: {len(report['parsed_records'])}\n")

    for rec in report["parsed_records"]:
        print(f"  [{rec['sku']}] {rec['name']} | Cat: {rec['category']} | Size: {rec['unit_capacity']}{rec['unit_of_measure']} | Price: {rec['base_price']} AZN")

    if report["warnings"]:
        print("\nWarnings:")
        for w in report["warnings"]:
            print(f"  - {w}")

    if not args.commit:
        print("\n[DRY RUN COMPLETE] No rows written to database. Use --commit flag to save records.")
    else:
        db = SessionLocal()
        try:
            location = db.query(Location).first()
            loc_id = str(location.id) if location else None
            
            res = importer.commit_import(
                db=db,
                parsed_records=report["parsed_records"],
                location_id=loc_id,
                initial_stock=args.stock
            )
            print(f"\n[COMMIT SUCCESSFUL] Products Created: {res['created']}, Products Updated: {res['updated']}")
        finally:
            db.close()


if __name__ == "__main__":
    main()