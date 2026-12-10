"""한국은행 ECOS 금리 수집 → fact_rate 적재.

항목 코드는 반드시 --list 로 확인한 뒤 SERIES 에 채운다. (TODO 표시 항목)

  python src/ecos_collect.py --list 817Y002        # 시장금리(일별) 항목 목록
  python src/ecos_collect.py --list 121Y002        # 예금은행 수신금리(신규취급액) 항목 목록
  python src/ecos_collect.py --start 20220101 --end 20261130
"""
import argparse
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import ECOS_API_KEY, connect, require  # noqa: E402

BASE = "https://ecos.bok.or.kr/api"

# series, 통계표코드, 주기(D/M), 항목코드
SERIES = [
    # 정책·단기시장금리 (일별)
    ("base_rate",   "722Y001", "D", "0101000"),     # 한국은행 기준금리
    ("call",        "817Y002", "D", "010101000"),   # 콜금리(1일, 전체거래)
    ("kofr",        "817Y002", "D", "010901000"),   # KOFR(공시RFR)
    ("cd91",        "817Y002", "D", "010502000"),   # CD(91일)
    ("cp91",        "817Y002", "D", "010503000"),   # CP(91일)
    # 파킹형 ETF의 경쟁 상품 금리 (일별)
    ("mmf7",        "817Y002", "D", "010501000"),   # MMF(7일)
    ("cma",         "817Y002", "D", "010504000"),   # CMA(수시형)
    # 예금은행 수신금리, 신규취급액 기준 (월별)
    ("dep_saving",  "121Y002", "M", "BEABAA2"),     # 저축성수신
    ("dep_lt6m",    "121Y002", "M", "BEABAA2111"),  # 정기예금(6개월 미만)
    ("dep_1y",      "121Y002", "M", "BEABAA2118"),  # 정기예금(1년)
]


def get(path: str) -> dict:
    url = f"{BASE}/{path}"
    data = requests.get(url, timeout=30).json()
    if "RESULT" in data:  # 오류나 데이터 없음은 RESULT 로 내려온다
        raise RuntimeError(f"{data['RESULT']}")
    return data


def list_items(stat_code: str):
    key = require(ECOS_API_KEY, "ECOS_API_KEY")
    rows = get(f"StatisticItemList/{key}/json/kr/1/1000/{stat_code}")["StatisticItemList"]["row"]
    for r in rows:
        print(f"{r['ITEM_CODE']:<14} {r['ITEM_NAME']:<40} 주기={r['CYCLE']} {r['START_TIME']}~{r['END_TIME']}")


def fetch(stat, cycle, item, start, end):
    key = require(ECOS_API_KEY, "ECOS_API_KEY")
    if cycle == "M":
        start, end = start[:6], end[:6]
    path = f"StatisticSearch/{key}/json/kr/1/100000/{stat}/{cycle}/{start}/{end}/{item}"
    for r in get(path)["StatisticSearch"]["row"]:
        t = r["TIME"]
        day = f"{t[:4]}-{t[4:6]}-{t[6:8] if cycle == 'D' else '01'}"
        yield day, r["DATA_VALUE"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", metavar="STAT_CODE")
    ap.add_argument("--start", default="20220101")
    ap.add_argument("--end", default="20261130")
    args = ap.parse_args()

    if args.list:
        list_items(args.list)
        return

    with connect() as conn, conn.cursor() as cur:
        for series, stat, cycle, item in SERIES:
            if not item:
                print(f"건너뜀: {series} (항목코드 TODO)")
                continue
            rows = [(d, series, cycle, v) for d, v in fetch(stat, cycle, item, args.start, args.end)]
            cur.executemany(
                """INSERT INTO fact_rate (bas_dd, series, cycle, value) VALUES (%s, %s, %s, %s)
                   ON CONFLICT (series, bas_dd) DO UPDATE SET value = EXCLUDED.value""",
                rows,
            )
            print(f"{series}: {len(rows)}건")
        conn.commit()


if __name__ == "__main__":
    main()
