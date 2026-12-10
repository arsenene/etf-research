"""data/raw/krx_csv/{종목코드}_{n}.csv → fact_etf_investor 적재.

KRX 정보데이터시스템 [13107] 투자자별 거래실적(개별종목)
설정: 일별추이 / 거래대금 / 순매수 / 상세보기 체크 / 단위 원  (CSV 인코딩 cp949)
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import KRX_CSV_DIR, connect  # noqa: E402

INSTITUTIONS = ["금융투자", "보험", "투신", "사모", "은행", "기타금융", "연기금 등"]
DETAIL = [*INSTITUTIONS, "기타법인", "개인", "외국인", "기타외국인"]
# 모든 종목에 공통으로 남기는 4구분. 상세 파일은 기관 = 7개 기관 합, 외국인 = 외국인 + 기타외국인
COMMON = ["기관", "기타법인", "개인", "외국인"]


def read(path: Path) -> pd.DataFrame:
    """상세 파일(수동, 11구분)과 요약 파일(pykrx 자동, 4구분)을 모두 읽는다.
    investor 값: 공통 4구분 + (상세 파일만) '상세:금융투자' 등."""
    isu_cd = path.name.split("_")[0].split(".")[0]
    df = pd.read_csv(path, encoding="cp949", thousands=",")
    if all(c in df.columns for c in DETAIL):
        detail = df[["일자", *DETAIL]].rename(columns={c: f"상세:{c}" for c in DETAIL})
        df["기관"] = df[INSTITUTIONS].sum(axis=1)
        df["외국인"] = df["외국인"] + df["기타외국인"]
        df = df[["일자", *COMMON]].merge(detail, on="일자")
    elif all(c in df.columns for c in COMMON):
        df = df[["일자", *COMMON]]
    else:
        raise SystemExit(f"{path.name}: 알 수 없는 열 구성 {list(df.columns)}")
    value_vars = [c for c in df.columns if c != "일자"]
    df = df.melt(id_vars="일자", value_vars=value_vars, var_name="investor", value_name="net_val")
    df["bas_dd"] = pd.to_datetime(df["일자"], format="%Y/%m/%d").dt.date
    df["isu_cd"] = isu_cd
    return df[["bas_dd", "isu_cd", "investor", "net_val"]]


def main():
    files = sorted(p for p in KRX_CSV_DIR.glob("*.csv") if p.name[0].isalnum() and "_" in p.name)
    if not files:
        raise SystemExit(f"파일 없음: {KRX_CSV_DIR}")
    df = pd.concat([read(p) for p in files]).drop_duplicates(["bas_dd", "isu_cd", "investor"])

    with connect() as conn, conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO fact_etf_investor (bas_dd, isu_cd, investor, net_val)
               VALUES (%s, %s, %s, %s)
               ON CONFLICT (bas_dd, isu_cd, investor) DO UPDATE SET net_val = EXCLUDED.net_val""",
            df.itertuples(index=False, name=None),
        )
        conn.commit()

    summary = df.groupby("isu_cd")["bas_dd"].agg(["min", "max", "nunique"])
    print(f"파일 {len(files)}개, {len(df):,}행 적재")
    print(summary.to_string())


if __name__ == "__main__":
    main()
