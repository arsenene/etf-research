"""1부 시장 분석: 금리 국면별로 ETF 자금이 어느 유형으로 갔나 (시장 성장 효과를 뺀 비율 기준)

산출물 (data/processed/):
  part1_phase_intensity.csv   국면 × 유형: 월평균 순유입(조), 시장 규모 대비 월 순유입률(%)
  part1_phase_sub.csv         국면 × 단기자금·채권 세부유형: 시장 규모 대비 월 순유입률(%)
  part1_monthly.csv           월 × 유형: 순유입, 직전 월말 시장 순자산, 순유입률, 금리·KOSPI200
  part1_corr.csv              유형별 월 순유입률과 금리·주식시장 지표의 상관계수

실행: python src/analysis_01_market.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.q import query  # noqa: E402

OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

END = "2026-11-30"
PHASES = [  # (이름, 시작, 끝) 기준금리 변경일 기준. 작업기록 '금리 국면' 표와 같다
    ("초저금리", "2020-03-17", "2021-08-25"),
    ("인상기", "2021-08-26", "2023-01-12"),
    ("고금리유지", "2023-01-13", "2024-10-10"),
    ("인하기", "2024-10-11", "2025-05-28"),
    ("저금리유지", "2025-05-29", "2026-07-15"),
    ("재인상기", "2026-07-16", END),
]
PHASE_NAMES = [p[0] for p in PHASES]
PHASE_SQL = "(VALUES " + ", ".join(
    f"({i}, '{n}', DATE '{s}', DATE '{e}')" for i, (n, s, e) in enumerate(PHASES, 1)
) + ") AS ph(ord, phase, s, e)"

# 세부유형: 단기자금은 sub_category, 채권은 종목명 규칙으로 4묶음
SUB = """CASE
    WHEN e.category = '단기자금' THEN '단기자금:' || COALESCE(e.sub_category, '기타')
    WHEN e.category = '채권' THEN '채권:' || CASE
        WHEN e.isu_nm ~ '[0-9]{2}-[0-9]{2}|만기' THEN '만기매칭'
        WHEN e.isu_nm ~ '미국|유로|아시아|선진|글로벌|달러|iShares' THEN '해외'
        WHEN e.isu_nm ~ '10년|20년|30년|장기|초장기|스트립|25년|32-|33-|53-' THEN '국내장기'
        ELSE '국내종합·단중기' END
END"""


def phase_table(group_expr: str, where: str = "TRUE") -> pd.DataFrame:
    """국면별: 월평균 순유입(조), 국면 평균 시장 순자산(조), 시장 규모 대비 월 순유입률(%)"""
    df = query(f"""
        WITH me AS (SELECT MAX(bas_dd) AS dd FROM fact_etf_daily GROUP BY DATE_TRUNC('month', bas_dd)),
        mkt AS (  -- 월말 전체 시장 순자산
            SELECT d.bas_dd, SUM(d.net_asset) AS mkt FROM fact_etf_daily d JOIN me ON d.bas_dd = me.dd GROUP BY 1),
        months AS (  -- 국면이 걸친 달력 월 수 (작업기록 첫 탐색 표와 같은 기준)
            SELECT ph.ord,
                   (EXTRACT(YEAR FROM ph.e) - EXTRACT(YEAR FROM ph.s)) * 12
                   + EXTRACT(MONTH FROM ph.e) - EXTRACT(MONTH FROM ph.s) + 1 AS n_month,
                   (SELECT AVG(mkt) FROM mkt WHERE mkt.bas_dd BETWEEN ph.s AND ph.e) AS avg_mkt
            FROM {PHASE_SQL}),
        fl AS (
            SELECT ph.ord, ph.phase, {group_expr} AS grp, SUM(f.net_flow) AS flow
            FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd)
            JOIN {PHASE_SQL} ON f.bas_dd BETWEEN ph.s AND ph.e
            WHERE {where}
            GROUP BY 1, 2, 3)
        SELECT fl.ord, fl.phase, fl.grp,
               fl.flow / m.n_month / 1e12           AS flow_month_tr,
               m.avg_mkt / 1e12                     AS avg_mkt_tr,
               100 * fl.flow / m.n_month / m.avg_mkt AS intensity_pct
        FROM fl JOIN months m USING (ord)
        WHERE fl.grp IS NOT NULL
        ORDER BY fl.ord, fl.grp""")
    for c in ("flow_month_tr", "avg_mkt_tr", "intensity_pct"):
        df[c] = df[c].astype(float)
    return df


def monthly_panel() -> pd.DataFrame:
    """월 × 유형 순유입률 + 금리·KOSPI200(KODEX 200 NAV) 월간 지표"""
    flow = query("""
        WITH me AS (SELECT DATE_TRUNC('month', bas_dd)::date AS month, MAX(bas_dd) AS dd
                    FROM fact_etf_daily GROUP BY 1),
        mkt AS (SELECT me.month, SUM(d.net_asset) AS mkt
                FROM fact_etf_daily d JOIN me ON d.bas_dd = me.dd GROUP BY 1),
        fl AS (SELECT DATE_TRUNC('month', f.bas_dd)::date AS month, e.category, SUM(f.net_flow) AS flow
               FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd) GROUP BY 1, 2)
        SELECT fl.month, fl.category, fl.flow,
               LAG(mkt.mkt) OVER (PARTITION BY fl.category ORDER BY fl.month) AS prev_mkt
        FROM fl JOIN mkt USING (month) ORDER BY 1, 2""")
    flow["flow"] = flow["flow"].astype(float)
    flow["prev_mkt"] = flow["prev_mkt"].astype(float)
    flow["intensity_pct"] = 100 * flow["flow"] / flow["prev_mkt"]

    rate = query("""
        SELECT DATE_TRUNC('month', bas_dd)::date AS month,
               AVG(value) FILTER (WHERE series = 'base_rate') AS base_rate,
               AVG(value) FILTER (WHERE series = 'cd91')      AS cd91
        FROM fact_rate GROUP BY 1 ORDER BY 1""")
    k200 = query("""
        WITH me AS (SELECT MAX(bas_dd) AS dd FROM fact_etf_daily GROUP BY DATE_TRUNC('month', bas_dd))
        SELECT DATE_TRUNC('month', d.bas_dd)::date AS month, d.nav
        FROM fact_etf_daily d JOIN me ON d.bas_dd = me.dd WHERE d.isu_cd = '069500' ORDER BY 1""")
    ind = rate.merge(k200, on="month", how="left").astype({"base_rate": float, "cd91": float, "nav": float})
    ind["base_chg_3m"] = ind["base_rate"] - ind["base_rate"].shift(3)   # 최근 3개월 기준금리 변화(%p)
    ind["k200_ret_1m"] = 100 * ind["nav"].pct_change()                  # KOSPI200 월 수익률(%)
    ind["k200_ret_3m"] = 100 * ind["nav"].pct_change(3)
    return flow.merge(ind.drop(columns="nav"), on="month", how="left")


def main():
    cat = phase_table("e.category")
    sub = phase_table(SUB, "e.category IN ('단기자금', '채권')")
    panel = monthly_panel()

    cat.to_csv(OUT / "part1_phase_intensity.csv", index=False, encoding="utf-8-sig")
    sub.to_csv(OUT / "part1_phase_sub.csv", index=False, encoding="utf-8-sig")
    panel.to_csv(OUT / "part1_monthly.csv", index=False, encoding="utf-8-sig")

    # 상관: 초저금리 시작(2020-04) 이후 월 데이터. 기술통계일 뿐 인과가 아님.
    # 커버드콜처럼 2023년 이후 생긴 유형은 시간 추세가 섞이므로, 양쪽에서 선형 추세를 뺀 상관(dt_)도 함께 본다
    p = panel[(panel["month"] >= pd.Timestamp("2020-04-01").date()) & (panel["month"] <= pd.Timestamp(END).date())]
    xs = ("base_rate", "base_chg_3m", "k200_ret_1m", "k200_ret_3m")

    def detrend(s: pd.Series) -> pd.Series:
        t = np.arange(len(s))
        b = np.polyfit(t, s.to_numpy(dtype=float), 1)
        return s - np.polyval(b, t)

    rows = []
    for c, g in p.groupby("category"):
        g = g.dropna(subset=["intensity_pct", *xs]).sort_values("month")
        rows.append({"category": c, "n": len(g),
                     **{f"corr_{x}": g["intensity_pct"].corr(g[x]) for x in xs},
                     **{f"dt_{x}": detrend(g["intensity_pct"]).corr(detrend(g[x])) for x in xs}})
    corr = pd.DataFrame(rows)
    corr.to_csv(OUT / "part1_corr.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 250)
    pd.set_option("display.float_format", "{:.2f}".format)
    print("== 시장 규모 대비 월 순유입률(%) ==")
    print(cat.pivot(index="grp", columns="phase", values="intensity_pct")[PHASE_NAMES])
    print("\n== 국면 평균 시장 순자산(조) ==")
    print(cat.drop_duplicates("phase").set_index("phase")["avg_mkt_tr"][PHASE_NAMES].to_frame().T)
    print("\n== 세부유형 월평균 순유입(조) ==")
    print(sub.pivot(index="grp", columns="phase", values="flow_month_tr")[PHASE_NAMES])
    print("\n== 세부유형 월 순유입률(%) ==")
    print(sub.pivot(index="grp", columns="phase", values="intensity_pct")[PHASE_NAMES])
    print("\n== 월 순유입률과의 상관 (2020-04 ~ 2026-11) ==")
    print(corr.set_index("category"))


if __name__ == "__main__":
    main()
