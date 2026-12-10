import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

KRX_API_KEY = os.getenv("KRX_API_KEY", "")
ECOS_API_KEY = os.getenv("ECOS_API_KEY", "")

RAW_DIR = ROOT / "data" / "raw"
KRX_API_DIR = RAW_DIR / "krx_api" / "etf_daily"
KRX_CSV_DIR = RAW_DIR / "krx_csv"
SQL_DIR = ROOT / "sql"

PG = dict(
    host=os.getenv("PG_HOST", "localhost"),
    port=int(os.getenv("PG_PORT", "5432")),
    user=os.getenv("PG_USER", "postgres"),
    password=os.getenv("PG_PASSWORD", "postgres"),
    dbname=os.getenv("PG_DB", "etf_research"),
)


def connect(dbname=None, autocommit=False):
    import psycopg

    params = dict(PG)
    if dbname:
        params["dbname"] = dbname
    return psycopg.connect(**params, autocommit=autocommit)


def require(value, name):
    if not value or value.startswith("여기에"):
        raise SystemExit(f"[설정 필요] .env 파일에 {name} 값을 입력하세요.")
    return value
