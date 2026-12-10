"""3부 금리 관계 점검: 1부의 '금리 수준과 함께 움직였다'가 다른 설명으로도 남는지 확인한다

1. 기준금리 결정일 전후 비교: 결정일 전 20거래일과 후 20거래일의 시장 규모 대비 순유입률 차이를
   인상·인하별로 평균하고, 아무 날짜를 같은 수만큼 골랐을 때(플라시보 5,000회)와 비교한다.
2. 시차 상관: 월 순유입률과 n개월 전 '3개월 기준금리 변화'의 상관(n = 0~12). 양쪽 선형 추세 제거.
3. 회귀: 월 순유입률 = 기준금리 수준 + 3개월 금리 변화 + KOSPI200 3개월 수익률 + 시간 추세.
   표준오차는 Newey-West(시차 3). 기술통계 보강용이며 인과 추정이 아니다.

산출물 (data/processed/):
  part3_events.csv        결정일 목록 (날짜, 인상·인하, 변경 폭)
  part3_event_diff.csv    결정일 × 유형: 전후 20거래일 순유입률(%)과 차이(%p)
  part3_event_summary.csv 인상·인하 × 유형: 평균 차이, 플라시보 분포 백분위
  part3_event_path.csv    인상·인하 × 유형 × 상대 거래일(-20~+19): 누적 순유입률 평균(%)
  part3_lag_corr.csv      유형 × 시차: 상관계수
  part3_regression.csv    유형 × 변수: 계수, Newey-West t값

실행: python src/analysis_03_rate_check.py  (1부를 먼저 실행해 part1_monthly.csv 가 있어야 한다)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.q import query  # noqa: E402

OUT = ROOT / "data" / "processed"
W = 20            # 전후 창 (거래일)
N_PLACEBO = 5000
OTHER = {"레버리지·인버스", "원자재", "외화단기자금", "리츠·인프라", "통화"}
TYPES = ["단기자금", "채권", "커버드콜", "국내주식", "해외주식", "혼합·자산배분", "기타"]


def type_of(c: pd.Series) -> pd.Series:
    return c.where(~c.isin(OTHER), "기타")


def daily() -> tuple[pd.DataFrame, pd.Series]:
    """거래일 × 유형 순유입, 거래일별 시장 순자산"""
    fl = query("""
        SELECT f.bas_dd, e.category, SUM(f.net_flow) AS flow
        FROM v_etf_flow_daily f JOIN dim_etf e USING (isu_cd) GROUP BY 1, 2""")
    fl["type"] = type_of(fl["category"])
    fl = fl.groupby(["bas_dd", "type"])["flow"].sum().astype(float).unstack(fill_value=0.0)
    na = query("SELECT bas_dd, SUM(net_asset) AS na FROM fact_etf_daily GROUP BY 1 ORDER BY 1")
    na = na.set_index("bas_dd")["na"].astype(float)
    fl = fl.reindex(na.index, fill_value=0.0)[TYPES]
    return fl, na


def events(days: pd.Index) -> pd.DataFrame:
    r = query("SELECT bas_dd, value FROM fact_rate WHERE series = 'base_rate' ORDER BY 1")
    r["value"] = r["value"].astype(float)
    ch = r[r["value"].diff().fillna(0) != 0].copy()
    ch["chg"] = r["value"].diff()[ch.index]
    ch["kind"] = np.where(ch["chg"] > 0, "인상", "인하")
    d = pd.Index(days)
    ch["t0"] = [d.searchsorted(x) for x in ch["bas_dd"]]          # 결정일 당일 또는 다음 거래일
    ch["full"] = (ch["t0"] - W - 1 >= 0) & (ch["t0"] + W - 1 < len(d))
    return ch.rename(columns={"bas_dd": "date", "value": "rate"}).reset_index(drop=True)


def window_diff(cum: np.ndarray, na: np.ndarray, t0: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """cum: 누적 순유입(거래일 × 유형). 전 20일·후 20일 순유입 ÷ 창 시작 직전 시장 순자산(%)"""
    base = na[t0 - W - 1][:, None]
    pre = (cum[t0 - 1] - cum[t0 - W - 1]) / base * 100
    post = (cum[t0 + W - 1] - cum[t0 - 1]) / base * 100
    return pre, post


def event_study(fl: pd.DataFrame, na: pd.Series, ev: pd.DataFrame):
    cum = fl.cumsum().to_numpy()
    nav = na.to_numpy()
    e = ev[ev["full"]]
    pre, post = window_diff(cum, nav, e["t0"].to_numpy())
    diff = pd.DataFrame(post - pre, columns=TYPES)
    rows = []
    for i, (_, x) in enumerate(e.iterrows()):
        for j, t in enumerate(TYPES):
            rows.append({"date": x["date"], "kind": x["kind"], "type": t,
                         "pre_pct": pre[i, j], "post_pct": post[i, j], "diff_pp": diff.iat[i, j]})
    ed = pd.DataFrame(rows)

    # 플라시보: 같은 방식으로 계산 가능한 모든 거래일
    allt = np.arange(W + 1, len(nav) - W + 1)
    ppre, ppost = window_diff(cum, nav, allt)
    pdiff = ppost - ppre
    rng = np.random.default_rng(0)
    summ = []
    for kind, g in ed.groupby("kind"):
        n = g["date"].nunique()
        draws = pdiff[rng.integers(0, len(allt), size=(N_PLACEBO, n))].mean(axis=1)   # N_PLACEBO × 유형
        for j, t in enumerate(TYPES):
            m = g.loc[g["type"] == t, "diff_pp"].mean()
            summ.append({"kind": kind, "type": t, "n_events": n, "mean_diff_pp": m,
                         "share_pos": (g.loc[g["type"] == t, "diff_pp"] > 0).mean(),
                         "placebo_pctile": (draws[:, j] < m).mean() * 100,
                         "placebo_p5": np.percentile(draws[:, j], 5),
                         "placebo_p95": np.percentile(draws[:, j], 95)})

    # 평균 경로: 창 시작 직전 대비 누적 순유입률
    path = []
    for kind, g in e.groupby("kind"):
        t0 = g["t0"].to_numpy()
        base = nav[t0 - W - 1][:, None]
        for k in range(-W, W):
            v = (cum[t0 + k] - cum[t0 - W - 1]) / base * 100
            for j, t in enumerate(TYPES):
                path.append({"kind": kind, "type": t, "day": k, "cum_pct": v[:, j].mean()})
    return ed, pd.DataFrame(summ), pd.DataFrame(path)


def detrend(s: pd.Series) -> pd.Series:
    t = np.arange(len(s))
    return s - np.polyval(np.polyfit(t, s.to_numpy(dtype=float), 1), t)


def newey_west(X: np.ndarray, y: np.ndarray, lags: int = 3):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    u = y - X @ beta
    n = len(y)
    xu = X * u[:, None]
    S = xu.T @ xu
    for l in range(1, lags + 1):
        w = 1 - l / (lags + 1)
        g = xu[l:].T @ xu[:-l]
        S += w * (g + g.T)
    inv = np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(inv @ S @ inv))
    return beta, beta / se, 1 - (u @ u) / ((y - y.mean()) @ (y - y.mean())), n


def monthly_checks():
    p = pd.read_csv(OUT / "part1_monthly.csv", parse_dates=["month"])
    p = p[(p["month"] >= "2020-04-01") & (p["month"] <= "2026-11-30")].copy()
    p["type"] = type_of(p["category"])
    p = p.groupby(["month", "type"]).agg(intensity_pct=("intensity_pct", "sum"), base_rate=("base_rate", "first"),
                                         base_chg_3m=("base_chg_3m", "first"), k200_ret_3m=("k200_ret_3m", "first")
                                         ).reset_index()
    lag_rows, reg_rows = [], []
    for t, g in p.groupby("type"):
        g = g.sort_values("month").set_index("month")
        y = detrend(g["intensity_pct"])
        for k in range(0, 13):
            x = g["base_chg_3m"].shift(k)
            ok = x.notna()
            lag_rows.append({"type": t, "lag": k, "r": y[ok].corr(detrend(x[ok])), "n": int(ok.sum())})
        d = g.dropna(subset=["base_chg_3m", "k200_ret_3m"])
        cols = ["base_rate", "base_chg_3m", "k200_ret_3m"]
        X = np.column_stack([np.ones(len(d)), d[cols].to_numpy(), np.arange(len(d)) / 12])
        beta, tv, r2, n = newey_west(X, d["intensity_pct"].to_numpy())
        for name, b, tt in zip(["const"] + cols + ["trend_year"], beta, tv):
            reg_rows.append({"type": t, "var": name, "coef": b, "t": tt, "r2": r2, "n": n})
    return pd.DataFrame(lag_rows), pd.DataFrame(reg_rows)


def main():
    fl, na = daily()
    ev = events(fl.index)
    ed, summ, path = event_study(fl, na, ev)
    lag, reg = monthly_checks()

    ev.drop(columns=["t0"]).to_csv(OUT / "part3_events.csv", index=False, encoding="utf-8-sig")
    ed.to_csv(OUT / "part3_event_diff.csv", index=False, encoding="utf-8-sig")
    summ.to_csv(OUT / "part3_event_summary.csv", index=False, encoding="utf-8-sig")
    path.to_csv(OUT / "part3_event_path.csv", index=False, encoding="utf-8-sig")
    lag.to_csv(OUT / "part3_lag_corr.csv", index=False, encoding="utf-8-sig")
    reg.to_csv(OUT / "part3_regression.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 250)
    pd.set_option("display.float_format", "{:.3f}".format)
    print(ev[["date", "rate", "chg", "kind", "full"]])
    print("\n== 결정일 전후 20거래일 순유입률 차이 (%p) ==")
    print(summ.pivot(index="type", columns="kind", values=["mean_diff_pp", "share_pos", "placebo_pctile"]).loc[TYPES])
    print("\n== 시차 상관 (n개월 전 3개월 금리 변화) ==")
    print(lag.pivot(index="type", columns="lag", values="r").loc[TYPES])
    print("\n== 회귀 계수 (t값) ==")
    print(reg.pivot(index="type", columns="var", values="coef").loc[TYPES])
    print(reg.pivot(index="type", columns="var", values="t").loc[TYPES])
    print(reg.drop_duplicates("type").set_index("type")["r2"].loc[TYPES])


if __name__ == "__main__":
    main()
