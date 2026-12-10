"""data/manual/etf_fee.csv → dim_etf.total_fee_bp (총보수 %, bp로 저장)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ROOT, connect  # noqa: E402

df = pd.read_csv(ROOT / "data" / "manual" / "etf_fee.csv", dtype={"isu_cd": str}).dropna(subset=["total_fee_pct"])
with connect() as conn:
    conn.cursor().executemany(
        "UPDATE dim_etf SET total_fee_bp = %s WHERE isu_cd = %s",
        [(round(r.total_fee_pct * 100, 2), r.isu_cd) for r in df.itertuples()],
    )
    conn.commit()
print(f"총보수 {len(df)}종목 반영")
