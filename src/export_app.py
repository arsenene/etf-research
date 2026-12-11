"""공개 앱용 집계 파일 내보내기: 로컬 PostgreSQL → app/data/*.csv

앱은 DB에 접속하지 않고 이 파일들만 읽는다. 원천은 공개 데이터(KRX·ECOS)의 집계다.
먼저 1부·2부·3부·4부 분석을 실행해 data/processed/ 를 최신으로 만든 뒤 실행할 것.

산출물 (app/data/):
  monthly.csv          월 × 운용사 × 분석 그룹: 추정 순유입, 월말 순자산
  rates.csv            월평균 금리 (기준금리, CD91, KOFR)
  phase_rates.csv      국면별 기준금리 평균 (일별 값 평균)
  decomp_seg.csv       구간(국면 경계로 자른 달력 월) × 운용사 × 분석 그룹: 직전 순자산, 순유입 (요인 분해용)
  products.csv         상품별 속성, 국면별 순유입, 최근 12개월 순유입, 11/30 순자산
  phase_intensity.csv  국면 × 유형 시장 규모 대비 월 순유입률   (1부 결과 복사)
  phase_sub.csv        국면 × 단기자금·채권 세부유형           (1부)
  corr.csv             유형별 순유입률과 금리·주식시장 상관      (1부)
  manager_phase.csv    그룹 × 국면 × 운용사 순유입 점유율        (2부)
  age_matched.csv      신상품 상장 90·180일 시점 순자산         (2부)
  event_summary.csv    기준금리 결정일 전후 순유입률 차이·플라시보 (3부)
  event_diff.csv       결정일 × 유형 전후 순유입률              (3부)
  lag_corr.csv         유형 × 시차 상관                          (3부)
  regression.csv       유형 × 변수 회귀 계수·Newey-West t값      (3부)

실행: python src/export_app.py
"""
import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.analysis_01_market import PHASE_SQL  # noqa: E402
from src.analysis_02_capture import GRP  # noqa: E402
from src.q import query  # noqa: E402

SRC = ROOT / "data" / "processed"
OUT = ROOT / "app" / "data"
OUT.mkdir(parents=True, exist_ok=True)


def save(df, name):
    df.to_csv(OUT / name, index=False, encoding="utf-8")
    print(f"{name:22s} {len(df):>6,} 행")


def decomp_segments() -> pd.DataFrame:
    """순유입 요인 분해용 구간 자료.

    각 국면을 달력 월로 잘라 구간을 만들고(국면 경계에서도 자름),
    구간 × 운용사 × 분석 그룹마다 구간 시작 직전 거래일 순자산(na0)과 구간 중 추정 순유입(flow)을 낸다.
    """
    from src.analysis_01_market import PHASES
    segs = []
    for i, (name, s, e) in enumerate(PHASES, 1):
        for ms in pd.date_range(pd.Timestamp(s).replace(day=1), e, freq="MS"):
            a, b = max(ms, pd.Timestamp(s)), min(ms + pd.offsets.MonthEnd(0), pd.Timestamp(e))
            segs.append((i, name, a.date(), b.date()))
    seg_sql = "(VALUES " + ", ".join(
        f"({o}, '{n}', DATE '{a}', DATE '{b}')" for o, n, a, b in segs) + ") AS sg(ord, phase, s, e)"
    df = query(f"""
        WITH sg AS (SELECT * FROM {seg_sql}),
        d0 AS (SELECT sg.ord, sg.phase, sg.s, (SELECT MAX(bas_dd) FROM fact_etf_daily WHERE bas_dd < sg.s) AS dd
               FROM sg),
        na0 AS (SELECT d0.ord, d0.phase, d0.s, f.isu_cd, f.net_asset::numeric AS na0, 0::numeric AS flow
                FROM d0 JOIN fact_etf_daily f ON f.bas_dd = d0.dd WHERE f.net_asset > 0),
        fl AS (SELECT sg.ord, sg.phase, sg.s, f.isu_cd, 0::numeric AS na0, SUM(f.net_flow) AS flow
               FROM sg JOIN v_etf_flow_daily f ON f.bas_dd BETWEEN sg.s AND sg.e
               GROUP BY 1, 2, 3, 4),
        u AS (SELECT * FROM na0 UNION ALL SELECT * FROM fl)
        SELECT u.ord, u.phase, u.s AS seg, COALESCE(b.manager, '기타/미매핑') AS manager,
               {GRP} AS grp, SUM(u.na0) AS na0, SUM(u.flow) AS flow
        FROM u JOIN dim_etf e USING (isu_cd) LEFT JOIN dim_brand b ON b.brand = e.brand
        GROUP BY 1, 2, 3, 4, 5 ORDER BY 1, 3, 4, 5""")
    df[["na0", "flow"]] = df[["na0", "flow"]].astype(float).round(0)
    return df


def main():
    monthly = query(f"""
        SELECT v.month, v.manager, v.category, {GRP.replace('e.', 'v.')} AS grp,
               SUM(v.net_flow) AS flow, SUM(v.net_asset) AS na, COUNT(*) FILTER (WHERE v.net_asset > 0) AS n
        FROM v_monthly v
        GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4""")
    monthly[["flow", "na"]] = monthly[["flow", "na"]].astype(float).round(0)
    save(monthly, "monthly.csv")

    rates = query("""
        SELECT month, series, value FROM v_rate_monthly
        WHERE series IN ('base_rate', 'cd91', 'kofr') ORDER BY 1""")
    rates = rates.pivot(index="month", columns="series", values="value").reset_index()
    save(rates, "rates.csv")

    ph_rate = query(f"""
        SELECT ph.ord, ph.phase, AVG(r.value) AS base_rate
        FROM fact_rate r JOIN {PHASE_SQL} ON r.bas_dd BETWEEN ph.s AND ph.e
        WHERE r.series = 'base_rate' GROUP BY 1, 2 ORDER BY 1""")
    save(ph_rate, "phase_rates.csv")

    prod = pd.read_csv(SRC / "part2_products.csv", dtype={"isu_cd": str})
    prod = prod.drop(columns=[c for c in prod.columns if c.startswith("na_start_")] + ["na_last_day"])
    save(prod, "products.csv")

    save(decomp_segments(), "decomp_seg.csv")

    for src, dst in [("part1_phase_intensity.csv", "phase_intensity.csv"),
                     ("part1_phase_sub.csv", "phase_sub.csv"),
                     ("part1_corr.csv", "corr.csv"),
                     ("part2_manager_phase.csv", "manager_phase.csv"),
                     ("part2_age_matched.csv", "age_matched.csv"),
                     ("part3_event_summary.csv", "event_summary.csv"),
                     ("part3_event_diff.csv", "event_diff.csv"),
                     ("part3_lag_corr.csv", "lag_corr.csv"),
                     ("part3_regression.csv", "regression.csv"),
                     ("part4_age_excl.csv", "age_excl.csv"),
                     ("part4_new_share.csv", "new_share.csv"),
                     ("part4_regression_ex6m.csv", "regression_ex6m.csv")]:
        shutil.copyfile(SRC / src, OUT / dst)
        print(f"{dst:22s} 복사")


if __name__ == "__main__":
    main()
