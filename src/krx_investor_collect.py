"""pykrx로 ETF 투자자별 거래대금 순매수(일별)를 자동 수집 → data/raw/krx_csv/{코드}_auto.csv

수동 다운로드([13107])와 같은 형식(cp949, 같은 열 이름)으로 저장하므로 load_investor.py 로 그대로 적재된다.
.env 에 KRX_ID, KRX_PW 가 필요하다 (pykrx가 KRX 로그인에 사용).

  python src/krx_investor_collect.py --test 488770
  python src/krx_investor_collect.py
"""
import argparse
import datetime as dt
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import KRX_CSV_DIR, connect  # noqa: E402  (.env 로드가 pykrx import 보다 먼저)

from pykrx import stock  # noqa: E402

TICKERS = ["488770", "0043B0", "455890",   # 머니마켓
           "459580", "357870", "477080",   # CD금리
           "423160", "449170", "479520"]   # KOFR
END = "20261130"
CHUNK_DAYS = 365 * 2 - 5   # KRX 조회 최대 2년


def listing_date(isu_cd: str) -> str:
    with connect() as conn:
        row = conn.execute("SELECT first_seen FROM dim_etf WHERE isu_cd = %s", (isu_cd,)).fetchone()
    return row[0].strftime("%Y%m%d") if row else "20200102"


def chunks(start: str, end: str):
    s = dt.datetime.strptime(start, "%Y%m%d").date()
    e = dt.datetime.strptime(end, "%Y%m%d").date()
    while s <= e:
        t = min(s + dt.timedelta(days=CHUNK_DAYS), e)
        yield s.strftime("%Y%m%d"), t.strftime("%Y%m%d")
        s = t + dt.timedelta(days=1)


def fetch(isu_cd: str, start: str, end: str) -> pd.DataFrame:
    parts = []
    for a, b in chunks(start, end):
        df = stock.get_etf_trading_volume_and_value(a, b, isu_cd, "거래대금", "순매수")
        parts.append(df)
        time.sleep(1)
    df = pd.concat(parts)
    df = df[~df.index.duplicated()].sort_index(ascending=False)
    df = df[["기관", "기타법인", "개인", "외국인"]]
    df.index = pd.to_datetime(df.index).strftime("%Y/%m/%d")
    df.index.name = "일자"
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", metavar="ISU_CD", help="최근 1개월만 받아서 열 구조 출력")
    ap.add_argument("--all-parking", action="store_true", help="파킹형 전체 종목 수집")
    ap.add_argument("--since", metavar="YYYYMMDD", help="증분 수집: 이 날짜부터 --end 까지만 받아 {코드}_inc.csv 로 저장")
    ap.add_argument("--end", default=END, metavar="YYYYMMDD")
    args = ap.parse_args()

    if args.test:
        df = stock.get_etf_trading_volume_and_value("20261101", END, args.test, "거래대금", "순매수")
        print(df.shape)
        print(list(df.columns))
        print(df.head(3).to_string())
        return

    tickers = TICKERS
    if args.all_parking:  # 파킹형(머니마켓·CD금리·KOFR) 전체
        with connect() as conn:
            tickers = [r[0] for r in conn.execute(
                "SELECT isu_cd FROM dim_etf WHERE sub_category IN ('머니마켓','CD금리','KOFR') "
                "AND last_seen = (SELECT MAX(bas_dd) FROM fact_etf_daily) ORDER BY isu_cd")]  # 상장폐지 제외
    if args.since:  # 주간 갱신(update_weekly.py)용 증분 수집
        for isu_cd in tickers:
            try:
                df = fetch(isu_cd, args.since, args.end)
            except Exception as e:
                print(f"{isu_cd}: 증분 수집 실패 ({type(e).__name__}) → 건너뜀")
                continue
            df.to_csv(KRX_CSV_DIR / f"{isu_cd}_inc.csv", encoding="cp949")
            print(f"{isu_cd}: {args.since}~{args.end}, {len(df)}행 → {isu_cd}_inc.csv")
        return
    for isu_cd in tickers:
        if (KRX_CSV_DIR / f"{isu_cd}_auto.csv").exists():
            print(f"{isu_cd}: 자동 수집 파일 있음 → 건너뜀")
            continue
        manual = [p for p in KRX_CSV_DIR.glob(f"{isu_cd}_*.csv*") if "_auto" not in p.name]
        if manual:
            print(f"{isu_cd}: 수동 상세 파일 있음 → 건너뜀")
            continue
        start = listing_date(isu_cd)
        try:
            df = fetch(isu_cd, start, END)
        except Exception as e:  # 조회 실패 종목은 기록하고 다음으로
            print(f"{isu_cd}: 수집 실패 ({type(e).__name__}) → 건너뜀")
            continue
        path = KRX_CSV_DIR / f"{isu_cd}_auto.csv"
        df.to_csv(path, encoding="cp949")
        print(f"{isu_cd}: {start}~{END}, {len(df)}행 → {path.name}")


if __name__ == "__main__":
    main()
