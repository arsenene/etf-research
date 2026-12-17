"""2부 경쟁 분석: 유형별 수요를 어느 운용사·상품이 받았나

점유율 지표가 두 가지이며 분모가 다르다. 보고서·앱에서 이름을 구분해 쓸 것
  (가) 운용사 순유입 점유율 (mgr_pos_share, 국면별 운용사 표)
      운용사 안의 상품 유입·유출을 먼저 상계한 뒤, 그 국면·그 유형에서 순유입이 양수인 운용사들의 합계 대비 몫
      한계: 순유입 운용사가 하나뿐이면 소액이어도 100%. 순유입액과 함께 볼 것
  (나) 상품 순유입 점유율 (product_pos_share, 상장 연도별 표)
      상품 단위로 음수 순유입을 0으로 둔 뒤, 양의 상품별 순유입 합계 대비 몫. 같은 회사 안의 유출과 상계하지 않음

지표 (국면 단위로 합산. 월 단위는 순유입 운용사가 한두 곳뿐인 달이 많아 흔들림이 큼)
  - 순유입액: 국면 중 추정 순유입 합계 (유출 포함한 실제 값)
  - 시작 순자산 점유율: 국면 시작 직전 거래일 순자산 기준
  - 포착 배율: 운용사 순유입 점유율 ÷ 시작 순자산 점유율. 1보다 크면 기존 규모보다 유입을 많이 받음
      시작 순자산이 0이면(그 국면 신규 진입) 배율은 비움. 시작 점유율이 몇 %인 소형사는 배율이 10배를 넘기 쉬워 해석 주의
  - 순유입은 상장 첫날 순자산을 포함하지 않음(1부와 같은 정의). 상장 연도별 비교는 첫날이 포함된 11/30 순자산도 함께 볼 것

산출물 (data/processed/):
  part2_manager_phase.csv   그룹 × 국면 × 운용사
  part2_products.csv        상품별 속성·국면별 순유입·최근 12개월 순유입
  part2_cohort.csv          머니마켓액티브·커버드콜: 상장 연도별 묶음의 최근 12개월 성과
  part2_maturity.csv        만기매칭 채권: 운용사 × 국면 순유입과 만기 상환 추정액
  part2_age_matched.csv     머니마켓액티브·커버드콜: 상장 90일·180일 후 순자산 (상품 나이를 맞춘 비교)
      11/30 하루 기준 비교는 최근 상장 상품일수록 기간이 짧아 불리하므로, 성공률 비교는 이 표로 할 것

실행: python src/analysis_02_capture.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.analysis_01_market import END, PHASE_NAMES, PHASE_SQL, PHASES  # noqa: E402
from src.q import query  # noqa: E402

OUT = ROOT / "data" / "processed"
L12_START = "2025-12-01"            # 최근 12개월: 2025-12-01 ~ 2026-11-30
TOP2 = ("삼성자산운용", "미래에셋자산운용")
FOCUS = tuple(sys.argv[1:])        # 실행할 때 운용사명을 넘기면 그 운용사를 따로 출력한다

# 분석 그룹: 단기자금·채권·커버드콜은 세부로 쪼갠다
GRP = """CASE
    WHEN e.category = '단기자금' THEN '단기자금:' || COALESCE(e.sub_category, '기타')
    WHEN e.category = '채권' THEN '채권:' || CASE
        WHEN e.isu_nm ~ '[0-9]{2}-[0-9]{2}|만기' THEN '만기매칭'
        WHEN e.isu_nm ~ '미국|유로|아시아|선진|글로벌|달러|iShares' THEN '해외'
        WHEN e.isu_nm ~ '10년|20년|30년|장기|초장기|스트립|25년|32-|33-|53-' THEN '국내장기'
        ELSE '국내종합·단중기' END
    WHEN e.category = '커버드콜' THEN '커버드콜:' || CASE
        WHEN e.isu_nm ~ '국채' THEN '채권형'
        WHEN e.isu_nm ~ '미국|나스닥|S&P|테슬라|팔란티어|차이나|항셍|알리바바|빅테크|AI|500|국제금' THEN '해외기초'
        ELSE '국내기초' END
    ELSE e.category
END"""


def products() -> pd.DataFrame:
    """상품별 속성 + 국면별 순유입 + 국면 시작 직전 순자산 + 11/30 순자산 + 최근 12개월 순유입"""
    attr = query(f"""
        SELECT e.isu_cd, e.isu_nm, COALESCE(b.manager, '기타/미매핑') AS manager,
               e.category, {GRP} AS grp, e.first_seen, e.last_seen,
               COALESCE(d.net_asset, 0) AS na_end,
               (SELECT d2.net_asset FROM fact_etf_daily d2
                 WHERE d2.isu_cd = e.isu_cd AND d2.bas_dd = e.last_seen) AS na_last_day
        FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand
        LEFT JOIN fact_etf_daily d ON d.isu_cd = e.isu_cd AND d.bas_dd = '{END}'""")
    flow = query(f"""
        SELECT f.isu_cd, ph.phase, SUM(f.net_flow) AS flow
        FROM v_etf_flow_daily f JOIN {PHASE_SQL} ON f.bas_dd BETWEEN ph.s AND ph.e
        GROUP BY 1, 2""")
    start = query(f"""
        WITH s AS (SELECT ph.phase, (SELECT MAX(bas_dd) FROM fact_etf_daily WHERE bas_dd < ph.s) AS dd
                   FROM {PHASE_SQL})
        SELECT d.isu_cd, s.phase, d.net_asset AS na_start
        FROM s JOIN fact_etf_daily d ON d.bas_dd = s.dd""")
    l12 = query(f"""
        SELECT isu_cd, SUM(net_flow) AS flow_12m FROM v_etf_flow_daily
        WHERE bas_dd BETWEEN '{L12_START}' AND '{END}' GROUP BY 1""")

    f = flow.pivot(index="isu_cd", columns="phase", values="flow").reindex(columns=PHASE_NAMES)
    f.columns = [f"flow_{c}" for c in f.columns]
    s = start.pivot(index="isu_cd", columns="phase", values="na_start").reindex(columns=PHASE_NAMES)
    s.columns = [f"na_start_{c}" for c in s.columns]
    df = attr.set_index("isu_cd").join(f).join(s).join(l12.set_index("isu_cd")).reset_index()
    num = [c for c in df.columns if c.startswith(("flow", "na_"))]
    df[num] = df[num].astype(float).fillna(0.0)
    df["launch_year"] = pd.to_datetime(df["first_seen"]).dt.year
    # 2020-01-02 첫 수집일에 이미 있던 종목은 상장 연도를 알 수 없음
    df.loc[df["first_seen"].astype(str) == "2020-01-02", "launch_year"] = np.nan
    return df


def manager_phase(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for ph in PHASE_NAMES:
        g = p.groupby(["grp", "manager"]).agg(flow=(f"flow_{ph}", "sum"), na_start=(f"na_start_{ph}", "sum"))
        g = g[(g["flow"] != 0) | (g["na_start"] != 0)].reset_index()
        g["phase"] = ph
        rows.append(g)
    m = pd.concat(rows, ignore_index=True)
    key = ["grp", "phase"]
    m["grp_flow"] = m.groupby(key)["flow"].transform("sum")
    m["pos_sum"] = m["flow"].clip(lower=0).groupby([m["grp"], m["phase"]]).transform("sum")
    m["n_pos"] = (m["flow"] > 0).groupby([m["grp"], m["phase"]]).transform("sum")
    m["mgr_pos_share"] = np.where(m["flow"] > 0, m["flow"] / m["pos_sum"].replace(0, np.nan), np.nan)
    m["start_share"] = m["na_start"] / m.groupby(key)["na_start"].transform("sum").replace(0, np.nan)
    m["capture_ratio"] = np.where(m["start_share"] > 0, m["mgr_pos_share"] / m["start_share"], np.nan)
    m["phase_ord"] = m["phase"].map({n: i for i, n in enumerate(PHASE_NAMES)})
    return m.sort_values(["grp", "phase_ord", "flow"], ascending=[True, True, False]).drop(columns="phase_ord")


def cohort(p: pd.DataFrame, grps: list[str]) -> pd.DataFrame:
    """상장 연도별 묶음: 최근 12개월 순유입과 그 몫, 상위 2사 여부, 11/30 순자산 1,000억 이상 상품 수"""
    rows = []
    for g in grps:
        sub = p[p["grp"].str.startswith(g)].copy()
        sub["cohort"] = sub["launch_year"].map(lambda y: "2020-01-02 이전 상장" if pd.isna(y) else str(int(y)))
        sub["top2"] = np.where(sub["manager"].isin(TOP2), "상위2사", "그 외")
        pos12 = sub["flow_12m"].clip(lower=0).sum()
        for (c, t), x in sub.groupby(["cohort", "top2"]):
            rows.append({"group": g, "cohort": c, "top2": t, "n": len(x),
                         "n_alive": int((x["na_end"] > 0).sum()),
                         "n_1000eok": int((x["na_end"] >= 1e11).sum()),
                         "na_end_tr": x["na_end"].sum() / 1e12,
                         "flow_12m_tr": x["flow_12m"].sum() / 1e12,
                         "product_pos_share": x["flow_12m"].clip(lower=0).sum() / pos12 if pos12 else np.nan})
    return pd.DataFrame(rows)


def age_matched(grps: list[str], days=(90, 180)) -> pd.DataFrame:
    """상장 후 N일 시점(그 이전 마지막 거래일) 순자산과, 첫날 설정분을 뺀 상장 후 N일간 추정 순유입.
    2024년 이후 상장, 기준일까지 N일이 지난 상품만"""
    rows = []
    for g in grps:
        cond = "e.sub_category = '머니마켓'" if g == "단기자금:머니마켓" else "e.category = '커버드콜'"
        for n in days:
            df = query(f"""
                SELECT e.isu_cd, e.isu_nm, e.first_seen, COALESCE(b.manager, '기타/미매핑') AS manager,
                       (SELECT d.net_asset FROM fact_etf_daily d WHERE d.isu_cd = e.isu_cd
                         AND d.bas_dd <= e.first_seen + {n} ORDER BY d.bas_dd DESC LIMIT 1) AS na,
                       (SELECT d.net_asset FROM fact_etf_daily d WHERE d.isu_cd = e.isu_cd
                         AND d.bas_dd = e.first_seen) AS na0,
                       (SELECT COALESCE(SUM(v.net_flow), 0) FROM v_etf_flow_daily v WHERE v.isu_cd = e.isu_cd
                         AND v.bas_dd > e.first_seen AND v.bas_dd <= e.first_seen + {n}) AS flow
                FROM dim_etf e LEFT JOIN dim_brand b ON b.brand = e.brand
                WHERE {cond} AND e.first_seen >= '2024-01-01' AND e.first_seen + {n} <= DATE '{END}'""")
            df[["na", "na0", "flow"]] = df[["na", "na0", "flow"]].astype(float)
            df["group"], df["days"] = g, n
            rows.append(df)
    out = pd.concat(rows, ignore_index=True)
    out["launch_year"] = pd.to_datetime(out["first_seen"]).dt.year
    out["top2"] = np.where(out["manager"].isin(TOP2), "상위2사", "그 외")
    return out


def maturity(p: pd.DataFrame) -> pd.DataFrame:
    """만기매칭: 국면별 순유입 vs 그 국면에 상장폐지된 상품의 마지막 날 순자산(만기 상환 추정액)"""
    mm = p[p["grp"] == "채권:만기매칭"].copy()
    mm["delist_phase"] = None
    for n, s, e in PHASES:
        hit = (mm["last_seen"].astype(str) >= s) & (mm["last_seen"].astype(str) <= e) & (mm["last_seen"].astype(str) < END)
        mm.loc[hit, "delist_phase"] = n
    rows = []
    for ph in PHASE_NAMES:
        for mgr, x in mm.groupby("manager"):
            flow = x[f"flow_{ph}"].sum()
            red = x.loc[x["delist_phase"] == ph, "na_last_day"].sum()
            if flow or red:
                rows.append({"phase": ph, "manager": mgr, "flow_tr": flow / 1e12, "redemption_tr": red / 1e12})
    return pd.DataFrame(rows)


def main():
    p = products()
    m = manager_phase(p)
    c = cohort(p, ["단기자금:머니마켓", "커버드콜"])
    mt = maturity(p)
    am = age_matched(["단기자금:머니마켓", "커버드콜"])

    p.to_csv(OUT / "part2_products.csv", index=False, encoding="utf-8-sig")
    m.to_csv(OUT / "part2_manager_phase.csv", index=False, encoding="utf-8-sig")
    c.to_csv(OUT / "part2_cohort.csv", index=False, encoding="utf-8-sig")
    mt.to_csv(OUT / "part2_maturity.csv", index=False, encoding="utf-8-sig")
    am.to_csv(OUT / "part2_age_matched.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 300)
    pd.set_option("display.float_format", "{:.2f}".format)

    def show(grp, phases, top=6):
        for ph in phases:
            x = m[(m["grp"] == grp) & (m["phase"] == ph)].copy()
            if x.empty:
                continue
            tot = x["flow"].sum() / 1e12
            print(f"\n[{grp} / {ph}] 순유입 합계 {tot:.2f}조, 순유입 운용사 {int(x['n_pos'].iloc[0])}곳")
            x["flow_tr"] = x["flow"] / 1e12
            keep = pd.concat([x.head(top), x[x["manager"].isin(FOCUS)]]).drop_duplicates("manager")
            print(keep[["manager", "flow_tr", "mgr_pos_share", "start_share", "capture_ratio"]].to_string(index=False))

    show("단기자금:머니마켓", ["인하기", "저금리유지", "재인상기"])
    for g in ("커버드콜:국내기초", "커버드콜:해외기초", "커버드콜:채권형"):
        show(g, ["저금리유지", "재인상기"], top=5)

    print("\n== 상장 연도별: 최근 12개월 (2025-12 ~ 2026-11) ==")
    print(c.to_string(index=False))

    print("\n== 상장 N일 후 순자산 1,000억 이상 비율 (상품 나이를 맞춘 비교) ==")
    print(am.groupby(["group", "top2", "days", "launch_year"]).agg(
        n=("na", "size"), n_1000eok=("na", lambda s: int((s >= 1e11).sum())),
        median_eok=("na", lambda s: round(s.median() / 1e8))).to_string())

    if FOCUS:
        print(f"\n== {', '.join(FOCUS)}: 국면별 순유입(조)과 포착 배율 (순유입·시작 순자산 둘 다 0인 칸 제외) ==")
        t = m[m["manager"].isin(FOCUS)].copy()
        t["flow_tr"] = t["flow"] / 1e12
        print(t[["manager", "grp", "phase", "flow_tr", "mgr_pos_share", "start_share", "capture_ratio"]]
              .to_string(index=False))

    print("\n== 만기매칭: 운용사 × 국면 (조) ==")
    print(mt.pivot_table(index="manager", columns="phase", values=["flow_tr", "redemption_tr"], aggfunc="sum")
          .reindex(columns=PHASE_NAMES, level=1).fillna(0).round(2).to_string())


if __name__ == "__main__":
    main()
