"""4부 신상품 효과 점검: 1부의 국면별 순유입이 그 시기에 새로 상장된 상품에서 나왔는지 확인한다

1. 상장 후 경과 기간별 순유입률: 1부 국면별 순유입률을, 상장 후 3·6·12개월 안의 순유입을 뺀 값으로 다시 계산한다.
   (분모는 1부와 같으므로 제외 후 순유입률 = 1부 순유입률 × 제외 후 순유입 / 전체 순유입)
   2020-01-02 이전 상장 종목은 상장일을 알 수 없어 기존 상품으로 둔다.
2. 국면 안 신상품 몫: 그 국면 안에 상장한 상품으로 들어간 순유입 / 국면 전체 순유입
3. 회귀 재계산: 상장 6개월(182일) 안의 순유입을 뺀 월 순유입률로 3부 회귀를 다시 돌린다.

산출물 (data/processed/):
  part4_age_excl.csv        국면 × 유형: 전체·상장 3/6/12개월 제외 순유입률(%)
  part4_new_share.csv       국면 × 유형: 국면 안 상장 상품의 순유입 몫
  part4_regression_ex6m.csv 유형 × 변수: 상장 6개월 제외 기준 회귀 계수, Newey-West t값

실행: python src/analysis_04_supply.py  (1부·3부를 먼저 실행해야 한다)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.q import query  # noqa: E402
from src.analysis_01_market import PHASES, PHASE_SQL  # noqa: E402
from src.analysis_03_rate_check import newey_west  # noqa: E402

OUT = ROOT / "data" / "processed"
CATS = ["단기자금", "채권"]
# 상장 후 경과일 구간: 3 = 91일 미만, 6 = 182일 미만, 12 = 365일 미만, 99 = 그 이후 또는 상장일 모름
AGE = """CASE WHEN e.first_seen <= DATE '2020-01-02' THEN 99
              WHEN f.bas_dd - e.first_seen < 91 THEN 3
              WHEN f.bas_dd - e.first_seen < 182 THEN 6
              WHEN f.bas_dd - e.first_seen < 365 THEN 12 ELSE 99 END"""
EXCL = {"전체": [], "상장 3개월 제외": [3], "상장 6개월 제외": [3, 6], "상장 12개월 제외": [3, 6, 12]}


def flows() -> pd.DataFrame:
    """월 × 국면 × 유형 × 상장일 × 경과 구간별 순유입 (국면은 거래일 기준으로 붙인다)"""
    cats = ", ".join(f"'{c}'" for c in CATS)
    d = query(f"""
        SELECT DATE_TRUNC('month', f.bas_dd)::date AS month, ph.phase, e.category, e.first_seen,
               {AGE} AS age, SUM(f.net_flow) AS flow
        FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd)
        LEFT JOIN {PHASE_SQL} ON f.bas_dd BETWEEN ph.s AND ph.e
        WHERE e.category IN ({cats})
        GROUP BY 1, 2, 3, 4, 5""")
    d["flow"] = d["flow"].astype(float)
    d["first_seen"] = pd.to_datetime(d["first_seen"])
    d["month"] = pd.to_datetime(d["month"])
    return d


def phase_tables(d: pd.DataFrame):
    pi = pd.read_csv(OUT / "part1_phase_intensity.csv")
    span = {n: (pd.Timestamp(s), pd.Timestamp(e)) for n, s, e in PHASES}
    age_rows, new_rows = [], []
    for (ph, c), g in d.dropna(subset=["phase"]).groupby(["phase", "category"]):
        tot = g["flow"].sum()
        r_all = pi.loc[(pi["phase"] == ph) & (pi["grp"] == c), "intensity_pct"].item()
        row = {"phase": ph, "type": c}
        for name, drop in EXCL.items():
            row[name] = r_all * g.loc[~g["age"].isin(drop), "flow"].sum() / tot
        age_rows.append(row)
        s, e = span[ph]
        new = g.loc[g["first_seen"].between(s, e), "flow"].sum()
        new_rows.append({"phase": ph, "type": c, "flow_tr": tot / 1e12, "new_flow_tr": new / 1e12,
                         "new_share": new / tot if tot > 0 else np.nan})
    order = {n: i for i, (n, _, _) in enumerate(PHASES, 1)}
    out = []
    for rows in (age_rows, new_rows):
        t = pd.DataFrame(rows)
        t.insert(0, "ord", t["phase"].map(order))
        out.append(t.sort_values(["type", "ord"]).reset_index(drop=True))
    return out[0], out[1]


def regression_ex6m(d: pd.DataFrame) -> pd.DataFrame:
    """3부 회귀와 같은 식을, 상장 6개월 안의 순유입을 뺀 월 순유입률로 다시 추정한다"""
    p1 = pd.read_csv(OUT / "part1_monthly.csv", parse_dates=["month"])
    cov = p1.groupby("month")[["prev_mkt", "base_rate", "base_chg_3m", "k200_ret_3m"]].first()
    rows = []
    for c in CATS:
        g = d[d["category"] == c]
        for basis, drop in [("전체", []), ("상장 6개월 제외", [3, 6])]:
            fm = g.loc[~g["age"].isin(drop)].groupby("month")["flow"].sum()
            m = cov.join(fm.rename("flow"), how="left").fillna({"flow": 0.0})
            m = m[(m.index >= "2020-04-01") & (m.index <= "2026-11-30")].dropna(subset=["base_chg_3m", "k200_ret_3m", "prev_mkt"])
            y = 100 * m["flow"] / m["prev_mkt"]
            cols = ["base_rate", "base_chg_3m", "k200_ret_3m"]
            X = np.column_stack([np.ones(len(m)), m[cols].to_numpy(dtype=float), np.arange(len(m)) / 12])
            beta, tv, r2, n = newey_west(X, y.to_numpy(dtype=float))
            for name, b, tt in zip(["const"] + cols + ["trend_year"], beta, tv):
                rows.append({"type": c, "basis": basis, "var": name, "coef": b, "t": tt, "r2": r2, "n": n})
    return pd.DataFrame(rows)


def main():
    d = flows()
    age, new = phase_tables(d)
    reg = regression_ex6m(d)
    age.to_csv(OUT / "part4_age_excl.csv", index=False, encoding="utf-8-sig")
    new.to_csv(OUT / "part4_new_share.csv", index=False, encoding="utf-8-sig")
    reg.to_csv(OUT / "part4_regression_ex6m.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 200)
    pd.set_option("display.float_format", "{:.3f}".format)
    print("== 국면별 순유입률(%): 상장 후 기간 제외 ==")
    print(age.to_string(index=False))
    print("\n== 국면 안 상장 상품의 순유입 몫 ==")
    print(new.to_string(index=False))
    print("\n== 기준금리 계수 (전체 vs 상장 6개월 제외) ==")
    print(reg[reg["var"] == "base_rate"].to_string(index=False))


if __name__ == "__main__":
    main()
