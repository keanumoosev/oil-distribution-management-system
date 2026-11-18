import pandas as pd
from pathlib import Path

def create_sample_excel():
    data = [
        ["Price List", "", ""],
        ["Mühərrik Yağları", "", ""],
        ["E-TEC PAO BLACK EDITION 0W16 Metal", "4L", "72 AZN"],
        ["E-TEC PAO BLACK EDITION 0W16 Metal", "1L", "20 AZN"],
        ["E-TEC TEC 5W30 Plastic", "7L", "73 AZN"],
        ["E-TEC TEC 5W30 Plastic", "4L", "48 AZN"],
        ["Transmissiya Yağları", "", ""],
        ["E-TEC ATF III G Qırmızı", "4L", "45 AZN"],
        ["E-TEC ATF III G Qırmızı", "1L", "13.5 AZN"],
        ["Sürtkü Yağları", "", ""],
        ["E-TEC Heavy Duty Grease", "15 kg", "85 AZN"],
    ]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "synthetic"
    out_dir.mkdir(parents=True, exist_ok=True)
    file_path = out_dir / "sample_etec_pricelist.xlsx"

    df = pd.DataFrame(data)
    df.to_excel(file_path, index=False, header=False)
    print(f"Sample Excel generated at: {file_path}")

if __name__ == "__main__":
    create_sample_excel()