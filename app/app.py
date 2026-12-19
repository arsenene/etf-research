"""금리 국면별 국내 ETF 수요 변화와 운용사 라인업 분석 (공개 앱)

데이터는 app/data/*.csv (src/export_app.py 로 만든 집계 파일)만 읽는다.
실행: streamlit run app/app.py
"""
import hashlib
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"
END = "2026-11-30"
L12_START = "2025-12-01"
TOP2 = ("삼성자산운용", "미래에셋자산운용")

PHASES = [  # 기준금리 변경일 기준
    ("초저금리", "초저금리", "2020-03-17", "2021-08-25"),
    ("인상기", "인상기", "2021-08-26", "2023-01-12"),
    ("고금리유지", "고금리 유지", "2023-01-13", "2024-10-10"),
    ("인하기", "인하기", "2024-10-11", "2025-05-28"),
    ("저금리유지", "인하 후 동결", "2025-05-29", "2026-07-15"),
    ("재인상기", "재인상기", "2026-07-16", END),
]
PH_LABEL = {k: v for k, v, _, _ in PHASES}
PH_ORDER = [v for _, v, _, _ in PHASES]

# 색: 유형(정체성)마다 고정. 순서대로 배정하고 재사용하지 않는다
S = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
NAVY = "#0e1b2f"
INK, INK2, INK3, GRID, AXIS, MUTED = "#161b26", "#5b6474", "#8a93a3", "#edf0f4", "#d5dae2", "#c5ccd6"
NEG, POS = "#e0662f", "#257de0"
TYPES = ["국내주식", "해외주식", "단기자금", "채권", "커버드콜", "혼합·자산배분", "기타"]
TYPE_COLOR = dict(zip(TYPES, S))
OTHER = {"레버리지·인버스", "원자재", "외화단기자금", "리츠·인프라", "통화"}
SUB_LABEL = {"단기자금:머니마켓": "머니마켓액티브", "단기자금:CD금리": "CD금리", "단기자금:KOFR": "KOFR",
             "단기자금:단기채": "단기채", "단기자금:기타": "기타 단기자금"}
FONT = "'Pretendard Variable', Pretendard, -apple-system, 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif"

st.set_page_config(page_title="국내 ETF 수요와 운용사 라인업", page_icon="📊", layout="wide",
                   initial_sidebar_state="auto")


@alt.theme.register("etf", enable=True)
def theme():
    return alt.theme.ThemeConfig({"config": {
        "background": "transparent",
        "font": FONT,
        "view": {"stroke": None},
        "padding": {"left": 4, "right": 8, "top": 6, "bottom": 4},
        "axis": {"labelColor": INK2, "titleColor": INK3, "gridColor": GRID, "domainColor": AXIS,
                 "tickColor": AXIS, "labelFontSize": 12, "titleFontSize": 11.5, "titleFontWeight": 500,
                 "labelPadding": 6, "titlePadding": 10, "tickSize": 4},
        "axisX": {"grid": False},
        "legend": {"labelLimit": 0, "labelColor": INK2, "labelFontSize": 12.5, "orient": "top",
                   "symbolType": "circle", "symbolSize": 90, "columnPadding": 18, "padding": 0, "offset": 14},
        "header": {"labelColor": INK, "labelFontSize": 13.5, "labelFontWeight": 600, "titleFontSize": 0, "labelPadding": 8},
        "title": {"color": INK, "fontSize": 13.5, "anchor": "start", "fontWeight": 600, "offset": 12},
        "text": {"font": FONT},
    }})


# ---------------------------------------------------------------- 스타일
st.markdown(f"""
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css');
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp button, .stApp textarea,
.stMarkdown, [data-baseweb="select"], [data-baseweb="tab"] {{ font-family: {FONT}; }}
.stApp {{ background: #f4f6f9; }}
header[data-testid="stHeader"] {{ background: transparent; }}
/* 툴바 자체는 남긴다: 사이드바 펼침 버튼(stExpandSidebarButton)이 툴바 안에 있다 */
[data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stAppDeployButton"],
[data-testid="stDecoration"], #MainMenu, footer {{ display: none !important; }}
[data-testid="stToolbar"] {{ background: transparent; }}
[data-testid="stExpandSidebarButton"] {{ background: #fff; border: 1px solid #e3e7ee; border-radius: 10px;
  box-shadow: 0 1px 3px rgba(16,24,40,.08); }}
[data-testid="stMainBlockContainer"], .block-container {{ max-width: 1240px; padding-top: 1.6rem; padding-bottom: 5rem; }}
[data-testid="stVerticalBlock"] {{ gap: 1.1rem; }}

/* 히어로 */
.hero {{ position: relative; overflow: hidden; border-radius: 22px; padding: 44px 48px 40px; margin-bottom: 1rem;
  background: radial-gradient(1200px 400px at 85% -20%, #2a5ca8 0%, rgba(42,92,168,0) 60%),
              linear-gradient(135deg, #0b1628 0%, #12284a 100%); color: #fff; }}
.hero:after {{ content: ""; position: absolute; inset: 0; pointer-events: none; opacity: .18;
  background-image: linear-gradient(rgba(255,255,255,.08) 1px, transparent 1px),
                    linear-gradient(90deg, rgba(255,255,255,.08) 1px, transparent 1px);
  background-size: 36px 36px; mask-image: linear-gradient(90deg, transparent 30%, #000 100%); }}
.hero .eyebrow {{ display: inline-flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600;
  color: #9cc3ff; letter-spacing: .02em; }}
.hero .eyebrow:before {{ content: ""; width: 7px; height: 7px; border-radius: 50%; background: #4da3ff;
  box-shadow: 0 0 0 4px rgba(77,163,255,.18); }}
.hero h1 {{ font-size: 38px; line-height: 1.25; font-weight: 800; letter-spacing: -0.02em; margin: 14px 0 12px;
  color: #fff; padding: 0; }}
.hero .lede {{ font-size: 16.5px; line-height: 1.7; color: #c9d6ea; max-width: 760px; margin: 0; }}
.hero .chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 24px; }}
.hero .chip {{ font-size: 12.5px; color: #dbe6f6; background: rgba(255,255,255,.08);
  border: 1px solid rgba(255,255,255,.12); padding: 6px 12px; border-radius: 999px; }}
.hero .chip b {{ color: #fff; font-weight: 600; }}

/* 사이드바 */
section[data-testid="stSidebar"] {{ background: #fff; border-right: 1px solid #e6e9ef; }}
section[data-testid="stSidebar"] > div {{ padding-top: 0; }}
[data-testid="stSidebarUserContent"] {{ padding: 0 18px 24px; }}
[data-testid="stSidebarHeader"] {{ padding: 14px 18px 6px; height: auto; }}
.brand {{ display: flex; gap: 12px; align-items: center; padding: 4px 6px 22px; border-bottom: 1px solid #eef1f5; margin-bottom: 18px; }}
.brand .logo {{ width: 40px; height: 40px; border-radius: 11px; flex: none; display: grid; place-items: center;
  background: linear-gradient(135deg, #12284a, #2a5ca8); color: #fff; font-weight: 800; font-size: 15px; letter-spacing: -0.02em; }}
.brand .t {{ font-size: 15px; font-weight: 750; color: {INK}; line-height: 1.3; letter-spacing: -0.01em; }}
.brand .s {{ font-size: 12px; color: {INK3}; margin-top: 2px; }}
.nav-cap {{ font-size: 11.5px; font-weight: 700; color: {INK3}; letter-spacing: .06em; padding: 0 8px 8px; }}
[data-testid="stSidebar"] [role="radiogroup"] {{ gap: 3px; flex-direction: column; width: 100%; }}
[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]),
[data-testid="stSidebar"] [data-testid="stRadio"], [data-testid="stSidebar"] [data-testid="stRadio"] > div {{ width: 100% !important; }}
[data-testid="stSidebar"] [role="radiogroup"] > div {{ width: 100%; display: block; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] {{ width: 100% !important; max-width: none !important; box-sizing: border-box; margin: 0; padding: 11px 14px; border-radius: 10px;
  cursor: pointer; transition: background .15s; display: flex; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) {{ display: none; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] p {{ font-size: 14.5px; font-weight: 600; color: {INK2}; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover {{ background: #f2f4f8; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] {{ background: {NAVY}; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p {{ color: #fff; }}
.side-info {{ margin-top: 22px; padding: 16px 14px; border-radius: 12px; background: #f6f8fb; border: 1px solid #eef1f5; }}
.side-info .r {{ display: flex; justify-content: space-between; gap: 8px; font-size: 12.5px; padding: 4px 0; }}
.side-info .r span:first-child {{ color: {INK3}; }}
.side-info .r span:last-child {{ color: {INK}; font-weight: 600; text-align: right; }}
.side-note {{ font-size: 11.5px; color: {INK3}; line-height: 1.6; margin-top: 14px; padding: 0 6px; }}

/* 화면 제목 */
.phead {{ padding: 6px 2px 4px; }}
.phead .e {{ font-size: 13px; font-weight: 700; color: {POS}; letter-spacing: .02em; }}
.phead h2 {{ font-size: 30px; font-weight: 800; color: {INK}; letter-spacing: -0.02em; margin: 6px 0 8px; padding: 0; line-height: 1.3; }}
.phead p {{ font-size: 15px; color: {INK2}; line-height: 1.7; margin: 0; max-width: 860px; }}

/* 카드 */
[class*="st-key-card"] {{ background: #fff; border: 1px solid #e6e9ef; border-radius: 18px; padding: 26px 28px 24px;
  box-shadow: 0 1px 2px rgba(16,24,40,.04), 0 6px 20px rgba(16,24,40,.04); }}
.sec-eyebrow {{ font-size: 12.5px; font-weight: 700; color: {POS}; letter-spacing: .03em; margin-bottom: 6px; }}
.sec-title {{ font-size: 21px; font-weight: 700; color: {INK}; letter-spacing: -0.01em; line-height: 1.35; }}
.sec-desc {{ font-size: 14.5px; color: {INK2}; line-height: 1.65; margin-top: 6px; max-width: 900px; }}
.note {{ font-size: 13px; color: {INK3}; line-height: 1.6; }}
.callout {{ background: #f5f8fd; border: 1px solid #e1eaf7; border-radius: 12px; padding: 12px 16px;
  font-size: 13.5px; color: {INK2}; line-height: 1.65; }}
.callout b {{ color: {INK}; }}

/* KPI */
.kpis, .finds {{ margin-bottom: 0.9rem; }}
.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 14px; }}
.kpi {{ background: #fff; border: 1px solid #e6e9ef; border-radius: 16px; padding: 18px 20px;
  box-shadow: 0 1px 2px rgba(16,24,40,.04); }}
.kpi .l {{ font-size: 13px; color: {INK2}; font-weight: 500; }}
.kpi .v {{ font-size: 28px; font-weight: 750; color: {INK}; letter-spacing: -0.02em; margin-top: 6px; line-height: 1.2; }}
.kpi .v small {{ font-size: 15px; font-weight: 600; color: {INK2}; margin-left: 2px; }}
.kpi .s {{ font-size: 12.5px; color: {INK3}; margin-top: 4px; }}
.kpi .s.pos {{ color: #1a7f4b; }} .kpi .s.neg {{ color: #c24a17; }}

/* 발견 카드 */
.finds {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }}
.find {{ background: #fff; border: 1px solid #e6e9ef; border-radius: 16px; padding: 22px 22px 20px; display: flex;
  flex-direction: column; box-shadow: 0 1px 2px rgba(16,24,40,.04); }}
.find .tag {{ align-self: flex-start; font-size: 12px; font-weight: 700; color: {POS}; background: #eaf3fe;
  padding: 4px 10px; border-radius: 999px; }}
.find .num {{ font-size: 34px; font-weight: 800; color: {INK}; letter-spacing: -0.03em; margin: 14px 0 0; line-height: 1.1; }}
.find .cap {{ font-size: 12.5px; color: {INK3}; margin-top: 4px; }}
.find .h {{ font-size: 15.5px; font-weight: 700; color: {INK}; margin-top: 16px; line-height: 1.45; }}
.find .b {{ font-size: 13.5px; color: {INK2}; margin-top: 8px; line-height: 1.65; }}
.find.dark {{ background: {NAVY}; border-color: {NAVY}; }}
.find.dark .h {{ color: #fff; }} .find.dark .b {{ color: #b9c6da; }}

/* 국면 타임라인 */
.tl {{ display: flex; gap: 4px; margin-top: 18px; }}
.tl .seg {{ border-radius: 10px; padding: 12px 12px 11px; min-width: 104px; }}
.tl .seg .n {{ font-size: 13.5px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.tl .seg .d {{ font-size: 11.5px; opacity: .8; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.tl .seg .r {{ font-size: 18px; font-weight: 750; margin-top: 10px; letter-spacing: -0.01em; }}
.tl .seg .r small {{ font-size: 11.5px; font-weight: 500; opacity: .8; margin-left: 3px; }}

/* 안내 카드 */
.guide {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); gap: 14px; }}
.guide div.g {{ border: 1px solid #e6e9ef; background: #fbfcfe; border-radius: 14px; padding: 18px 20px; }}
.guide .t {{ font-size: 15px; font-weight: 700; color: {INK}; }}
.guide .t span {{ color: {POS}; margin-right: 6px; }}
.guide .x {{ font-size: 13.5px; color: {INK2}; margin-top: 6px; line-height: 1.6; }}

/* 정의 목록 */
.defs {{ display: grid; grid-template-columns: 200px 1fr; border-top: 1px solid #eef1f5; }}
.defs div {{ padding: 14px 4px; border-bottom: 1px solid #eef1f5; font-size: 14px; line-height: 1.65; color: {INK2}; }}
.defs div.k {{ font-weight: 700; color: {INK}; }}

.foot {{ text-align: center; font-size: 12.5px; color: {INK3}; margin-top: 18px; line-height: 1.7; }}

/* 입력 요소 */
[data-testid="stWidgetLabel"] p {{ font-size: 13px; font-weight: 600; color: {INK2}; }}
[data-baseweb="select"] > div {{ border-radius: 10px; border-color: #dfe3ea; background: #fff; }}
[data-testid="stDataFrame"] {{ border: 1px solid #eef1f5; border-radius: 12px; overflow: hidden; }}
@media (max-width: 900px) {{
  .kpis, .finds, .guide {{ grid-template-columns: 1fr 1fr; }}
  .hero {{ padding: 30px 26px; }} .hero h1 {{ font-size: 28px; }}
  .tl {{ flex-wrap: wrap; }} .tl .seg {{ flex: 1 1 30% !important; }}
}}
@media (max-width: 640px) {{
  [data-testid="stMainBlockContainer"], .block-container {{ padding-left: 14px; padding-right: 14px; padding-top: 3.2rem; }}
  .finds, .guide {{ grid-template-columns: 1fr; }}
  .kpis {{ grid-template-columns: 1fr 1fr; gap: 10px; }}
  .hero {{ padding: 24px 20px; border-radius: 16px; }} .hero h1 {{ font-size: 23px; }} .hero .lede {{ font-size: 14.5px; }}
  .defs {{ grid-template-columns: 1fr !important; }} .defs div.k {{ border-bottom: 0; padding-bottom: 0; }}
  .tl .seg {{ flex: 1 1 45% !important; min-width: 0; }}
}}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------- 데이터
def data_version() -> str:
    """데이터 파일 내용이 바뀌면 캐시를 새로 읽도록 쓰는 지문"""
    h = hashlib.md5()
    for f in sorted(DATA.glob("*.csv")):
        h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()


@st.cache_data
def load(version: str):
    m = pd.read_csv(DATA / "monthly.csv", parse_dates=["month"])
    m["type"] = np.where(m["category"].isin(OTHER), "기타", m["category"])
    r = pd.read_csv(DATA / "rates.csv", parse_dates=["month"])
    p = pd.read_csv(DATA / "products.csv", dtype={"isu_cd": str}, parse_dates=["first_seen", "last_seen"])
    p["type"] = np.where(p["category"].isin(OTHER), "기타", p["category"])
    pi = pd.read_csv(DATA / "phase_intensity.csv")
    ps = pd.read_csv(DATA / "phase_sub.csv")
    co = pd.read_csv(DATA / "corr.csv")
    mp = pd.read_csv(DATA / "manager_phase.csv")
    am = pd.read_csv(DATA / "age_matched.csv", dtype={"isu_cd": str})
    pr = pd.read_csv(DATA / "phase_rates.csv")
    ds = pd.read_csv(DATA / "decomp_seg.csv")
    chk = {n: pd.read_csv(DATA / f"{n}.csv") for n in ("event_summary", "event_diff", "lag_corr", "regression",
                                                        "age_excl", "new_share", "regression_ex6m")}
    for d in (pi, ps, mp, pr, ds, chk["age_excl"], chk["new_share"]):
        d["phase"] = d["phase"].map(PH_LABEL)
    return m, r, p, pi, ps, co, mp, am, pr, decompose(ds), chk


def decompose(d):
    """순유입 요인 분해. 구간(국면 경계에서 자른 달력 월)마다 구간 시작 순자산으로 계산한다.
    시장 효과 = 순자산 × 시장 순유입률, 구성 효과 = 그룹 순자산 × (그룹 순유입률 - 시장 순유입률),
    점유 효과 = 순유입 - 그룹 순자산 × 그룹 순유입률. 세 효과의 합은 순유입과 같다.
    직전 순자산이 없는 그룹(새 그룹)으로의 순유입은 점유 효과에 들어간다."""
    g = d.groupby(["seg", "grp"])[["na0", "flow"]].transform("sum")
    exist = g["na0"] > 0
    rg = np.where(exist, g["flow"] / g["na0"].where(exist, 1), 0.0)
    fe = d["flow"].where(exist, 0.0)
    rm = fe.groupby(d["seg"]).transform("sum") / d["na0"].groupby(d["seg"]).transform("sum")
    return d.assign(mkt=d["na0"] * rm, mix=d["na0"] * (rg - rm), share=d["flow"] - d["na0"] * rg)


M, R, P, PI, PS, CO, MP, AM, PR, DS, CHK = load(data_version())
ALIVE = P[P["na_end"] > 0]
MKT_NA = ALIVE["na_end"].sum()
MGRS = ALIVE.groupby("manager")["na_end"].sum().sort_values(ascending=False)
L12 = M[M["month"] >= L12_START]


def eok(x):
    return f"{x / 1e8:,.0f}억"


def jo(x, d=1):
    return f"{x / 1e12:,.{d}f}조"


def money(x):
    return jo(x) if abs(x) >= 1e12 else eok(x)


def short(n):
    """표 열 이름용 운용사 약칭"""
    if n.startswith("한국투자"):
        return "한국투자"
    for suf in ("투자신탁운용", "투자자산운용", "자산운용"):
        n = n.replace(suf, "")
    return n


def html(s):
    st.markdown(s, unsafe_allow_html=True)


def head(eyebrow, title, desc=None):
    html(f'<div class="sec-eyebrow">{eyebrow}</div><div class="sec-title">{title}</div>'
         + (f'<div class="sec-desc">{desc}</div>' if desc else ""))


def note(s):
    html(f'<div class="note">{s}</div>')


def kpis(items):
    """items: (라벨, 값, 보조문구, 보조문구 색 'pos'|'neg'|'')"""
    cells = "".join(f'<div class="kpi"><div class="l">{l}</div><div class="v">{v}</div>'
                    f'<div class="s {c}">{s}</div></div>' for l, v, s, c in items)
    html(f'<div class="kpis">{cells}</div>')


def card(key):
    return st.container(key=f"card_{key}")


def phase_rects():
    df = pd.DataFrame([{"s": s, "e": e, "i": i} for i, (_, v, s, e) in enumerate(PHASES)])
    df["s"], df["e"] = pd.to_datetime(df["s"]), pd.to_datetime(df["e"])
    return alt.Chart(df[df["i"] % 2 == 1]).mark_rect(color="#f3f5f8").encode(x="s:T", x2="e:T")


def phase_labels():
    df = pd.DataFrame([{"mid": pd.Timestamp(s) + (pd.Timestamp(e) - pd.Timestamp(s)) / 2, "phase": v}
                       for _, v, s, e in PHASES])
    return alt.Chart(df).mark_text(baseline="top", dy=4, fontSize=11.5, color=INK3, fontWeight=500).encode(
        x="mid:T", y=alt.value(0), text="phase:N")


def show_chart(ch, stretch=True):
    st.altair_chart(ch, width="stretch" if stretch else "content", theme=None)


NUM = st.column_config.NumberColumn


# ---------------------------------------------------------------- 주소(딥링크)
# 주소의 ?page=...&mon_type=... 값을 처음 한 번 위젯 값으로 옮기고, 실행이 끝날 때 현재 화면의 값을 주소에 다시 쓴다.
# 그래서 주소를 복사해 보내면 받은 사람도 같은 화면과 선택으로 열린다.
PAGE_KEYS = {"금리 국면별 수요": ["mon_type", "sub_part", "sup_part"], "금리 관계 점검": ["reg_var"],
             "운용사 라인업": ["mgr", "cmp", "share_type"], "순유입 요인 분해": ["dec_phase", "dec_unit", "dec_mgr", "dec_phase2"],
             "상품군 경쟁": ["grp", "age_days"]}
if "_link_loaded" not in st.session_state:
    st.session_state["_link_loaded"] = True
    for k in ["page"] + sum(PAGE_KEYS.values(), []):
        if k in st.query_params:
            v = st.query_params[k]
            st.session_state[k] = int(v) if k == "age_days" and v.isdigit() else v


def init(key, options, default):
    """위젯 값을 미리 정한다: 주소나 이전 선택이 보기에 없으면 기본값으로. 위젯에는 default를 넘기지 않는다"""
    if st.session_state.get(key) not in options:
        st.session_state[key] = default
    return key


def write_link(page):
    keys = ["page"] + PAGE_KEYS.get(page, [])
    st.query_params.from_dict({k: str(st.session_state[k]) for k in keys if st.session_state.get(k) is not None})


# ---------------------------------------------------------------- 사이드바
PAGES = ["개요", "금리 국면별 수요", "금리 관계 점검", "운용사 라인업", "순유입 요인 분해", "상품군 경쟁", "방법과 한계"]
with st.sidebar:
    html('<div class="brand"><div class="logo">ETF</div><div><div class="t">국내 ETF 수요와<br>운용사 라인업</div>'
         '<div class="s">금리 국면별 분석</div></div></div><div class="nav-cap">메뉴</div>')
    page = st.radio("메뉴", PAGES, key=init("page", PAGES, PAGES[0]), label_visibility="collapsed")
    html(f"""<div class="side-info">
      <div class="r"><span>데이터 기준일</span><span>{END}</span></div>
      <div class="r"><span>분석 기간</span><span>2020-01 ~ 2026-11</span></div>
      <div class="r"><span>종목</span><span>{len(P):,}개 (상장폐지 포함)</span></div>
      <div class="r"><span>자료</span><span>한국거래소 · 한국은행</span></div>
    </div>
    <div class="side-note">순유입은 상장좌수 변화로 추정한 값입니다. 정의와 한계는 '방법과 한계'에 있습니다.</div>""")


def page_head(eyebrow, title, desc):
    html(f'<div class="phead"><div class="e">{eyebrow}</div><h2>{title}</h2><p>{desc}</p></div>')


# ---------------------------------------------------------------- 개요
if page == "개요":
    html(f"""
    <div class="hero">
      <div class="eyebrow">국내 ETF 시장 리서치</div>
      <h1>금리 국면별 국내 ETF 수요 변화와<br>운용사 라인업 분석</h1>
      <p class="lede">금리 국면이 바뀔 때 국내 ETF 자금은 어떤 상품 유형으로 움직였고,
      각 운용사의 라인업은 그 변화를 얼마나 받아냈는가?</p>
      <div class="chips">
        <span class="chip">데이터 기준일 <b>{END}</b></span>
        <span class="chip">분석 기간 <b>2020-01 ~ 2026-11</b></span>
        <span class="chip">상장폐지 포함 <b>{len(P):,}종목</b></span>
        <span class="chip">자료 <b>한국거래소 · 한국은행</b></span>
      </div>
    </div>
    """)
    kpis([("ETF 시장 순자산", jo(MKT_NA), f"{END} 기준", ""),
          ("상장 종목", f"{len(ALIVE):,}<small>개</small>", f"운용사 {(MGRS > 0).sum()}곳", ""),
          ("최근 12개월 추정 순유입", jo(L12["flow"].sum()), "2025-12 ~ 2026-11", "pos"),
          ("국면 평균 시장 규모", "8<small>배</small>", "51.8조(초저금리) → 434.2조(재인상기)", "")])

    with card("timeline"):
        head("금리 국면", "기준금리 변경일로 나눈 여섯 국면",
             "국면 비교는 금액이 아니라 <b>시장 규모 대비 월 순유입률</b>로 합니다. 시장이 8배 커져서 금액으로 보면 뒤 국면이 과장되기 때문입니다.")
        days = [(pd.Timestamp(e) - pd.Timestamp(s)).days for _, _, s, e in PHASES]
        rate = PR.set_index("phase")["base_rate"]
        segs = ""
        for (_, v, s, e), d in zip(PHASES, days):
            r = rate[v]
            t = min(max((r - 0.5) / 3.0, 0), 1)
            c1 = np.array([226, 237, 251]); c2 = np.array([24, 78, 156])
            bg = "#%02x%02x%02x" % tuple((c1 + (c2 - c1) * t).astype(int))
            fg = "#fff" if t > 0.45 else INK
            segs += (f'<div class="seg" style="flex:{d} 1 0;background:{bg};color:{fg}">'
                     f'<div class="n">{v}</div><div class="d">{s[:7]} ~ {e[:7]}</div>'
                     f'<div class="r">{r:.2f}%<small>평균</small></div></div>')
        html(f'<div class="tl">{segs}</div>')
        note("칸 너비는 국면 길이, 색 농도는 국면 평균 기준금리(일별 값 평균)입니다. 재인상기는 2026-07-16 ~ 11-30의 5개월입니다.")

    html('<div class="sec-eyebrow" style="margin-top:10px">핵심 발견</div><div class="sec-title">데이터에서 확인한 여섯 가지</div>')
    # 카드 숫자는 모두 app/data CSV에서 계산한다 (CSV를 갱신하면 같이 바뀜)
    def pi_at(g, ph):
        return PI.loc[(PI["grp"] == g) & (PI["phase"] == ph), "intensity_pct"].item()

    hi = PH_LABEL["고금리유지"]
    cc_path = " → ".join(f"{pi_at('커버드콜', ph):.2f}%" for ph in PH_ORDER[2:])
    mm_last = PS.loc[(PS["grp"] == "단기자금:머니마켓") & (PS["phase"] == PH_ORDER[-1]), "flow_month_tr"].item()
    am90 = AM[(AM["group"] == "단기자금:머니마켓") & (AM["days"] == 90) & (AM["launch_year"] == 2024) & ~AM["manager"].isin(TOP2)]
    cc = P[P["category"] == "커버드콜"]
    cc_pos = cc["flow_12m"].fillna(0).clip(lower=0)
    cc_top2 = cc_pos[cc["manager"].isin(TOP2)].sum() / cc_pos.sum()
    def hits(group, year):
        x = AM[(AM["group"] == group) & (AM["days"] == 90) & (AM["launch_year"] == year) & ~AM["manager"].isin(TOP2)]
        return f"{(x['flow'] >= 1e11).sum()}/{len(x)}"
    mm_late = AM[(AM["group"] == "단기자금:머니마켓") & (AM["days"] == 90) & (AM["launch_year"] >= 2025) & ~AM["manager"].isin(TOP2)]
    AX, NS = CHK["age_excl"], CHK["new_share"].set_index(["type", "phase"])["new_share"]
    rx = CHK["regression_ex6m"].query("var == 'base_rate'").set_index(["type", "basis"])["coef"]

    def ax(t, ph, col="상장 6개월 제외"):
        return AX.loc[(AX["type"] == t) & (AX["phase"] == ph), col].item()
    dm = DS.groupby(["phase", "manager"])[["na0", "mix", "share"]].sum()
    dm = dm[dm["na0"] / dm.groupby("phase")["na0"].transform("sum") >= 0.01].drop(index="기타/미매핑", level=1, errors="ignore")
    dt = DS.groupby("manager")[["mix", "share"]].sum()

    finds = [
        ("고금리 유지", f"{NS[('단기자금', hi)]:.1%}", "고금리 유지기 단기자금 순유입 중 그 시기 신상품 몫",
         "고금리 유지기 채권·단기자금 유입이 가장 컸고, 대부분 그 시기 신상품으로 들어갔습니다",
         f"월 순유입률은 단기자금 {pi_at('단기자금', hi):.2f}%, 채권 {pi_at('채권', hi):.2f}%로 여섯 국면 중 가장 높았고, 신상품 몫은 채권도 {NS[('채권', hi)]:.1%}였습니다. "
         f"상장 6개월 안의 유입을 빼면 단기자금은 {ax('단기자금', hi):.2f}%로 재인상기({ax('단기자금', PH_ORDER[-1]):.2f}%)와 비슷해지고, "
         f"기준금리가 1%p 높을 때 채권 월 순유입률이 함께 높아지는 정도(회귀 계수)도 {rx[('채권', '전체')]:+.2f}%p → {rx[('채권', '상장 6개월 제외')]:+.2f}%p로 줄어듭니다. "
         "금리 수준 때문인지 신상품 공급 때문인지는 이 자료로 가를 수 없습니다."),
        ("커버드콜", f"{pi_at('커버드콜', PH_ORDER[-1]):.2f}%", "재인상기 월 순유입률",
         "커버드콜은 여러 금리 국면에 걸쳐 수요가 이어졌습니다",
         f"고금리 유지기 이후 {cc_path}로, 특정 금리 국면에 묶이지 않았습니다."),
        ("단기자금", f"{mm_last:.2f}조", "재인상기 머니마켓액티브 월평균 순유입",
         "단기자금 순유입의 중심이 머니마켓형으로 바뀌었습니다",
         "인하기부터 머니마켓액티브 순유입과 CD금리·KOFR형 순유출이 함께 나타납니다. 같은 투자자가 갈아탔는지는 집계 데이터로 알 수 없습니다."),
        ("머니마켓 경쟁", f"{(am90['flow'] >= 1e11).sum()} / {len(am90)}", "2024년 상장 삼성·미래에셋 외 상품 중 상장 후 90일 추가 순유입 1,000억 이상",
         "머니마켓액티브는 상위 2사 밖 신상품도 자리를 잡았습니다",
         f"한 상품이 순자산의 절반을 차지하는 집중 시장이지만, 늦게 나온 상품 중 {(am90['flow'] >= 1e11).sum()}개는 상장 후 90일 동안 1,000억 원 이상을 추가로 모았습니다. "
         f"첫날 설정분은 빼고 셌습니다(90일 시점 순자산으로 세면 {(am90['na'] >= 1e11).sum()}개). "
         f"2025년 이후 상장한 상위 2사(삼성·미래에셋) 외 상품은 {len(mm_late)}개뿐이라 그 뒤 흐름은 판단하기 이릅니다."),
        ("커버드콜 경쟁", hits("커버드콜", 2024).replace("/", " / "), "2024년 상장 삼성·미래에셋 외 상품 중 상장 후 90일 추가 순유입 1,000억 이상",
         "커버드콜은 상위 2사 밖 신상품이 자리 잡기 어려웠습니다",
         f"같은 기준으로 머니마켓액티브는 {hits('단기자금:머니마켓', 2024)}였습니다. 2025년 상장분은 {hits('커버드콜', 2025)}, 2026년은 {hits('커버드콜', 2026)}였고, "
         f"최근 12개월 자금이 들어온 상품들의 유입액 중 {cc_top2:.0%}가 상위 2사 상품으로 갔습니다."),
        ("요인 분해", jo(dm["share"].abs().sum()), f"점유 효과 절댓값 합계 · 구성 효과는 {jo(dm['mix'].abs().sum())}",
         "주요 운용사의 국면별 사례에서 점유 효과의 크기가 구성 효과보다 컸습니다",
         f"순자산 1% 이상 운용사의 국면별 {len(dm)}개 사례를 절댓값으로 더한 값입니다. 점유 효과에는 기존 순자산이 없던 새 상품군으로의 유입도 들어갑니다. "
         f"전체 기간 삼성은 구성 {jo(dt.loc['삼성자산운용', 'mix'])}·점유 {jo(dt.loc['삼성자산운용', 'share'])}, "
         f"미래에셋은 구성 {jo(dt.loc['미래에셋자산운용', 'mix'])}·점유 {jo(dt.loc['미래에셋자산운용', 'share'])}로 방향이 반대였습니다."),
    ]
    cells = "".join(f'<div class="find"><span class="tag">{t}</span><div class="num">{n}</div><div class="cap">{c}</div>'
                    f'<div class="h">{h}</div><div class="b">{b}</div></div>' for t, n, c, h, b in finds)
    html(f'<div class="finds">{cells}</div>')
    html('<div class="callout" style="margin-bottom:1rem"><b>읽을 때 주의할 점</b>: 순유입은 상장좌수 변화로 추정한 값이고, 금리와의 관계는 월별 자료로 본 기술통계입니다. '
         '인과관계로 읽지 않도록 각 화면에 정의와 한계를 함께 적었습니다.</div>')

    with card("guide"):
        head("둘러보기", "이 앱에서 볼 수 있는 것")
        html("""<div class="guide" style="margin-top:14px">
          <div class="g"><div class="t"><span>01</span>금리 국면별 수요</div><div class="x">유형별 순유입률, 월별 흐름과 기준금리, 단기자금·채권 세부 유형, 신상품을 뺀 순유입률, 금리·주식시장 지표와의 상관</div></div>
          <div class="g"><div class="t"><span>02</span>금리 관계 점검</div><div class="x">주식시장·추세를 통제한 회귀, 기준금리 결정일 전후 비교, 시차 상관으로 금리 수준과의 관계를 확인</div></div>
          <div class="g"><div class="t"><span>03</span>운용사 라인업</div><div class="x">운용사를 골라 시장 대비 유형 구성, 유형별 점유율 추이, 국면별 순유입, 상품 목록을 확인. 다른 운용사와 나란히 비교</div></div>
          <div class="g"><div class="t"><span>04</span>순유입 요인 분해</div><div class="x">운용사 순유입을 시장·구성·점유 효과로 나눠, 라인업이 국면별 수요에 맞았는지와 유형 안에서 이겼는지를 구분</div></div>
          <div class="g"><div class="t"><span>05</span>상품군 경쟁</div><div class="x">상품군을 골라 운용사별 순자산·순유입 몫과 신상품의 상장 후 순자산을 비교</div></div>
        </div>""")

# ---------------------------------------------------------------- 1. 금리 국면별 수요
elif page == "금리 국면별 수요":
    page_head("시장 분석", "금리 국면별 수요", "금리 국면마다 ETF 자금이 어느 유형으로 들어왔는지, 시장 규모 대비 비율로 비교합니다.")
    with card("phase"):
        head("01 · 국면별 비교", "유형별 시장 규모 대비 월 순유입률",
             "국면 월평균 추정 순유입 ÷ 국면 평균 월말 시장 순자산. 막대가 높을수록 그 국면에 시장 크기에 비해 많은 돈이 들어왔다는 뜻입니다.")
        show = st.multiselect("보고 싶은 유형", list(PI["grp"].unique()),
                              default=["단기자금", "채권", "커버드콜", "해외주식", "국내주식", "혼합·자산배분"])
        d = PI[PI["grp"].isin(show)].copy()
        d["색"] = d["grp"].map(lambda g: TYPE_COLOR.get(g, TYPE_COLOR["기타"]))
        if len(d):
            bars = alt.Chart().mark_bar(cornerRadiusEnd=4, size=24).encode(
                x=alt.X("phase:N", sort=PH_ORDER, title=None, axis=alt.Axis(labelAngle=-35, labelOverlap=False, ticks=False)),
                y=alt.Y("intensity_pct:Q", title="월 순유입률(%)", axis=alt.Axis(tickCount=5)),
                color=alt.Color("색:N", scale=None),
                tooltip=[alt.Tooltip("grp:N", title="유형"), alt.Tooltip("phase:N", title="국면"),
                         alt.Tooltip("intensity_pct:Q", title="월 순유입률(%)", format=".2f"),
                         alt.Tooltip("flow_month_tr:Q", title="월평균 순유입(조)", format=".2f")],
            ).properties(width=250, height=180)
            zero = alt.Chart().mark_rule(color=AXIS).encode(y=alt.datum(0))
            show_chart(alt.layer(bars, zero, data=d).facet(
                facet=alt.Facet("grp:N", sort=show, title=None), columns=3, spacing={"row": 24, "column": 22}
            ).resolve_scale(y="shared"), stretch=False)
        else:
            st.info("유형을 하나 이상 고르세요.")

    c1, c2 = st.columns([1, 1.6])
    with c1:
        with card("rate_phase"):
            head("참고", "국면별 기준금리 평균")
            rb = alt.Chart(PR).encode(
                x=alt.X("phase:N", sort=PH_ORDER, title=None, axis=alt.Axis(labelAngle=-35, labelOverlap=False, ticks=False)),
                y=alt.Y("base_rate:Q", title=None, scale=alt.Scale(domain=[0, 4]), axis=alt.Axis(tickCount=4, labelExpr="datum.value + '%'")))
            show_chart((rb.mark_bar(color=MUTED, size=26, cornerRadiusEnd=4).encode(
                tooltip=[alt.Tooltip("phase:N", title="국면"), alt.Tooltip("base_rate:Q", title="기준금리(%)", format=".2f")])
                + rb.mark_text(dy=-9, color=INK2, fontSize=12, fontWeight=600).encode(text=alt.Text("base_rate:Q", format=".2f")))
                .properties(height=230))
    with c2:
        with card("corr"):
            head("상관", "금리·주식시장 지표와 같이 움직였나",
                 "유형별 월 순유입률과 각 지표의 상관계수. 두 계열 모두 선형 추세를 뺐습니다.")
            cd = CO[["category", "dt_base_rate", "dt_base_chg_3m", "dt_k200_ret_3m"]].rename(columns={
                "category": "유형", "dt_base_rate": "기준금리 수준", "dt_base_chg_3m": "3개월 금리 변화",
                "dt_k200_ret_3m": "KOSPI200 3개월 수익률"})
            order = list(cd.sort_values("기준금리 수준", ascending=False)["유형"])
            cl = cd.melt("유형", var_name="지표", value_name="r")
            cl["흰글씨"] = cl["r"].abs() > 0.45
            base = alt.Chart(cl).encode(
                x=alt.X("지표:N", sort=["기준금리 수준", "3개월 금리 변화", "KOSPI200 3개월 수익률"], title=None,
                        axis=alt.Axis(orient="top", labelAngle=0, ticks=False, domain=False, labelFontWeight=600)),
                y=alt.Y("유형:N", sort=order, title=None, axis=alt.Axis(ticks=False, domain=False)))
            heat = base.mark_rect(cornerRadius=4, stroke="white", strokeWidth=2).encode(
                color=alt.Color("r:Q", scale=alt.Scale(domain=[-0.8, 0, 0.8], range=[NEG, "#f3f4f6", POS], interpolate="rgb"), legend=None),
                tooltip=["유형:N", "지표:N", alt.Tooltip("r:Q", title="상관계수", format="+.2f")])
            txt = base.mark_text(fontSize=12, fontWeight=600).encode(
                text=alt.Text("r:Q", format="+.2f"),
                color=alt.condition("datum.흰글씨", alt.value("white"), alt.value(INK)))
            show_chart((heat + txt).properties(height=alt.Step(25)))
            note("2020-04 ~ 2026-11, 80개월. 자기상관이 있는 월 자료라 유의성 판단에 쓰지 않았고, 인과관계도 아닙니다.")

    with card("monthly"):
        head("02 · 월별 흐름", "월 추정 순유입과 기준금리",
             "두 지표는 단위가 달라 축을 하나로 겹치지 않고 위아래로 나눴습니다. 옅은 회색 띠는 국면 구분입니다.")
        t = st.segmented_control("유형", TYPES, key=init("mon_type", TYPES, "단기자금")) or "단기자금"
        mm = M[M["type"] == t].groupby("month", as_index=False)[["flow", "na"]].sum()
        mm["순유입(조)"] = mm["flow"] / 1e12
        x = alt.X("month:T", title=None, axis=alt.Axis(format="%Y", tickCount="year", grid=False))
        flow_c = alt.Chart(mm).mark_bar(color=TYPE_COLOR[t], width=5, cornerRadius=1).encode(
            x=x, y=alt.Y("순유입(조):Q", title="월 추정 순유입(조 원)"),
            tooltip=[alt.Tooltip("month:T", title="월", format="%Y-%m"), alt.Tooltip("순유입(조):Q", format=",.2f")])
        rate_c = alt.Chart(R).mark_line(color=INK, strokeWidth=2, interpolate="step-after").encode(
            x=x, y=alt.Y("base_rate:Q", title="기준금리(%)", axis=alt.Axis(tickCount=3)),
            tooltip=[alt.Tooltip("month:T", title="월", format="%Y-%m"), alt.Tooltip("base_rate:Q", title="기준금리", format=".2f")])
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=AXIS).encode(y="y:Q")
        top = alt.layer(phase_rects(), zero, flow_c, phase_labels()).properties(height=250)
        bot = alt.layer(phase_rects(), rate_c).properties(height=110)
        show_chart(alt.vconcat(top, bot, spacing=14).resolve_scale(x="shared"))

    with card("sub"):
        head("03 · 세부 유형", "단기자금·채권 안에서는 어디로 갔나",
             "같은 단기자금 안에서도 국면에 따라 순유입이 몰린 상품이 다릅니다. 채권 세부 묶음은 종목명 규칙으로 나눴습니다.")
        part = st.segmented_control("유형", ["단기자금", "채권"], key=init("sub_part", ["단기자금", "채권"], "단기자금")) or "단기자금"
        sd = PS[PS["grp"].str.startswith(part)].copy()
        sd["세부"] = sd["grp"].map(lambda g: SUB_LABEL.get(g, g.split(":")[1]))
        subs = list(sd.groupby("세부")["intensity_pct"].apply(lambda s: s.abs().sum()).sort_values(ascending=False).index)[:4]
        sd = sd[sd["세부"].isin(subs)]
        sc = alt.Chart(sd).mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X("phase:N", sort=PH_ORDER, title=None, axis=alt.Axis(labelAngle=0, ticks=False, labelFontWeight=600)),
            xOffset=alt.XOffset("세부:N", sort=subs),
            y=alt.Y("intensity_pct:Q", title="월 순유입률(%)"),
            color=alt.Color("세부:N", sort=subs, scale=alt.Scale(range=S[:4]), title=None),
            tooltip=[alt.Tooltip("세부:N"), alt.Tooltip("phase:N", title="국면"),
                     alt.Tooltip("intensity_pct:Q", title="월 순유입률(%)", format=".2f"),
                     alt.Tooltip("flow_month_tr:Q", title="월평균 순유입(조)", format=".2f")])
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=AXIS).encode(y="y:Q")
        show_chart((sc + zero).properties(height=280))

    with card("supply"):
        head("04 · 신상품 효과", "그 시기 새로 상장된 상품을 빼면 정점이 남는가",
             "국면별 순유입률을 상장 후 3·6·12개월 안의 순유입을 뺀 값으로 다시 계산했습니다(분모는 같음). "
             "막대가 오른쪽으로 갈수록 갓 상장한 상품의 유입을 더 많이 뺀 값입니다.")
        sp = st.segmented_control("유형", ["단기자금", "채권"], key=init("sup_part", ["단기자금", "채권"], "단기자금")) or "단기자금"
        BASES = ["전체", "상장 3개월 제외", "상장 6개월 제외", "상장 12개월 제외"]
        ax_ = CHK["age_excl"]
        al = ax_[ax_["type"] == sp].melt(id_vars=["phase"], value_vars=BASES, var_name="기준", value_name="r")
        ac = alt.Chart(al).mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X("phase:N", sort=PH_ORDER, title=None, axis=alt.Axis(labelAngle=0, ticks=False, labelFontWeight=600)),
            xOffset=alt.XOffset("기준:N", sort=BASES),
            y=alt.Y("r:Q", title="월 순유입률(%)"),
            color=alt.Color("기준:N", sort=BASES, scale=alt.Scale(domain=BASES, range=["#0e3a75", "#3f7fd0", "#8db6ea", "#cfe0f6"]), title=None),
            tooltip=[alt.Tooltip("phase:N", title="국면"), alt.Tooltip("기준:N"), alt.Tooltip("r:Q", title="월 순유입률(%)", format=".2f")])
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=AXIS).encode(y="y:Q")
        show_chart((ac + zero).properties(height=260))
        ns_ = CHK["new_share"]
        nt = ns_[ns_["type"] == sp][["phase", "flow_tr", "new_flow_tr", "new_share"]].copy()
        nt["new_share"] = 100 * nt["new_share"]
        nt.columns = ["국면", "순유입(조)", "그 국면 신상품 순유입(조)", "신상품 몫"]
        st.dataframe(nt, hide_index=True, width="stretch", row_height=36, column_config={
            "순유입(조)": NUM(format="%.1f"), "그 국면 신상품 순유입(조)": NUM(format="%.1f"),
            "신상품 몫": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100)})
        html('<div class="callout"><b>읽는 법</b>: 고금리 유지기 단기자금·채권 유입의 약 4분의 3은 그 국면에 상장한 상품으로 들어갔습니다. '
             '상장 6개월 안의 유입을 빼면 단기자금의 고금리 유지기 값은 재인상기와 비슷해지고, 채권은 인상기보다 낮아집니다. '
             '투자자 수요가 먼저였는지 운용사의 신상품 공급이 먼저였는지는 이 자료로 가릴 수 없습니다.</div>')
        note("2020-01-02 이전 상장 종목은 상장일을 알 수 없어 기존 상품으로 둡니다. 순유입이 음수인 국면은 신상품 몫을 비웠습니다.")

# ---------------------------------------------------------------- 1-2. 금리 관계 점검
elif page == "금리 관계 점검":
    page_head("시장 분석", "금리 관계 점검",
              "'금리가 높은 국면에 채권·단기자금 순유입이 컸다'는 관찰이 주식시장 흐름이나 시간 추세로도 설명되는지, "
              "금리 결정에 바로 반응했는지, 시차가 있는지 세 가지 방법으로 확인합니다.")
    REG, ESUM, LAG = CHK["regression"], CHK["event_summary"], CHK["lag_corr"]
    CK_TYPES = ["단기자금", "채권", "커버드콜", "국내주식", "해외주식", "혼합·자산배분", "기타"]
    rb = REG[REG["var"] == "base_rate"].set_index("type")
    lb = LAG[LAG["type"] == "채권"].set_index("lag")["r"]
    eh = ESUM[(ESUM["kind"] == "인상") & (ESUM["type"] == "단기자금")].iloc[0]
    rx6 = CHK["regression_ex6m"].query("var == 'base_rate' and basis == '상장 6개월 제외'").set_index("type")[["coef", "t"]].stack()
    cells = [
        ("통제 후에도", f"{rb.loc['채권', 'coef']:+.2f}%p", f"기준금리 1%p당 채권 월 순유입률 · t값 {rb.loc['채권', 't']:.1f}",
         "통제 후에도 관계가 남았지만, 신상품 유입을 빼면 약해집니다",
         f"단기자금도 {rb.loc['단기자금', 'coef']:+.2f}%p(t값 {rb.loc['단기자금', 't']:.1f})였습니다. 상장 6개월 안의 유입을 빼면 "
         f"채권 {rx6.loc[('채권', 'coef')]:+.2f}%p(t값 {rx6.loc[('채권', 't')]:.1f}), 단기자금 {rx6.loc[('단기자금', 'coef')]:+.2f}%p(t값 {rx6.loc[('단기자금', 't')]:.1f})로 줄어듭니다."),
        ("결정일 반응", f"{eh['placebo_pctile']:.0f}번째", "인상 직후 단기자금 변화의 플라시보 백분위",
         "금리 결정 직후 20거래일의 변화는 우연 범위 안이었습니다",
         "인상 뒤 단기자금이 늘고 인하 뒤 줄어드는 방향은 맞지만, 아무 날짜를 같은 수만큼 골랐을 때의 90% 범위를 벗어나지 않았습니다."),
        ("시차", f"{lb.max():.2f}", f"채권 순유입률과 {int(lb.idxmax())}개월 전 금리 변화의 상관",
         "채권 수요는 금리 변화보다 몇 달 늦게 따라왔습니다",
         f"같은 달 상관은 {lb.loc[0]:.2f}였고 시차가 길수록 커졌습니다. 금리 인상 몇 달 뒤는 채권·단기자금 신상품 출시가 몰린 시기와도 겹칩니다."),
    ]
    html('<div class="finds">' + "".join(
        f'<div class="find"><span class="tag">{t}</span><div class="num">{n}</div><div class="cap">{c}</div>'
        f'<div class="h">{h}</div><div class="b">{b}</div></div>' for t, n, c, h, b in cells) + '</div>')

    with card("reg"):
        head("01 · 회귀", "다른 요인을 함께 넣었을 때 남는 관계",
             "유형별 월 순유입률(시장 규모 대비)을 기준금리 수준, 최근 3개월 금리 변화, KOSPI200 3개월 수익률, 시간 추세로 설명한 회귀입니다. "
             "점은 계수, 가로선은 95% 구간(Newey-West 표준오차, 시차 3)입니다. 가로선이 0을 지나지 않으면 관계가 뚜렷한 편입니다.")
        VARS = {"기준금리 수준": ("base_rate", "기준금리 1%p당 월 순유입률 변화(%p)"),
                "3개월 금리 변화": ("base_chg_3m", "3개월 금리 변화 1%p당 월 순유입률 변화(%p)"),
                "KOSPI200 3개월 수익률": ("k200_ret_3m", "수익률 1%p당 월 순유입률 변화(%p)")}
        vsel = st.segmented_control("변수", list(VARS), key=init("reg_var", list(VARS), "기준금리 수준")) or "기준금리 수준"
        vk, vt = VARS[vsel]
        rr = REG[REG["var"] == vk].copy()
        rr["se"] = rr["coef"] / rr["t"]
        rr["lo"], rr["hi"] = rr["coef"] - 1.96 * rr["se"], rr["coef"] + 1.96 * rr["se"]
        rr["뚜렷"] = (rr["lo"] > 0) | (rr["hi"] < 0)
        base = alt.Chart(rr).encode(y=alt.Y("type:N", sort=CK_TYPES, title=None,
                                            axis=alt.Axis(ticks=False, domain=False, labelFontWeight=600, labelFontSize=13)))
        tip = [alt.Tooltip("type:N", title="유형"), alt.Tooltip("coef:Q", title="계수", format="+.3f"),
               alt.Tooltip("t:Q", title="t값", format=".2f"), alt.Tooltip("lo:Q", title="95% 하한", format="+.3f"),
               alt.Tooltip("hi:Q", title="95% 상한", format="+.3f"), alt.Tooltip("r2:Q", title="R²", format=".2f")]
        whisk = base.mark_rule(strokeWidth=2.5, color=MUTED).encode(x=alt.X("lo:Q", title=vt), x2="hi:Q", tooltip=tip)
        dot = base.mark_circle(size=130, opacity=1, stroke="white", strokeWidth=1.5).encode(
            x="coef:Q", color=alt.condition("datum.뚜렷", alt.value(POS), alt.value(INK3)), tooltip=tip)
        lab = base.mark_text(dy=-13, fontSize=11.5, fontWeight=600, color=INK2).encode(x="coef:Q", text=alt.Text("coef:Q", format="+.2f"))
        zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=INK3, strokeDash=[4, 3]).encode(x="x:Q")
        show_chart(alt.layer(zero, whisk, dot, lab).properties(height=alt.Step(44)))
        if vk == "base_rate":
            html('<div class="callout"><b>신상품 효과</b>: 같은 식을 상장 6개월 안의 순유입을 뺀 월 순유입률로 다시 추정하면 기준금리 계수는 '
                 f'채권 {rb.loc["채권", "coef"]:+.2f} → {rx6.loc[("채권", "coef")]:+.2f}%p(t값 {rx6.loc[("채권", "t")]:.1f}), '
                 f'단기자금 {rb.loc["단기자금", "coef"]:+.2f} → {rx6.loc[("단기자금", "coef")]:+.2f}%p(t값 {rx6.loc[("단기자금", "t")]:.1f})로 줄어듭니다. '
                 '금리가 높던 시기에 신상품이 많이 나와, 금리 수준의 영향과 신상품 공급의 영향이 섞여 있습니다.</div>')
        note("2020-04 ~ 2026-11, 80개월(커버드콜 등 늦게 커진 유형은 앞 기간 값이 0에 가깝습니다). 파란 점은 95% 구간이 0을 지나지 않는 경우입니다. 관계의 크기를 보는 기술통계이며 인과 추정이 아닙니다.")

    with card("event"):
        head("02 · 결정일 전후", "기준금리를 바꾼 직후 자금이 움직였나",
             "결정일 후 20거래일 순유입률에서 결정일 전 20거래일 순유입률을 뺀 값의 평균입니다(시장 순자산 대비). "
             "회색 막대는 아무 거래일을 같은 수만큼 골라 5,000번 계산했을 때 나온 값의 90% 범위입니다. 점이 회색 막대 밖에 있어야 '우연보다 크다'고 볼 수 있습니다.")
        es = ESUM.copy()
        es["구분"] = es["kind"] + " (" + es["n_events"].astype(str) + "회)"
        es["밖"] = (es["mean_diff_pp"] < es["placebo_p5"]) | (es["mean_diff_pp"] > es["placebo_p95"])
        kinds = list(es.sort_values("kind", key=lambda k: k.map({"인상": 0, "인하": 1}))["구분"].unique())
        elim = max(es[["mean_diff_pp", "placebo_p5", "placebo_p95"]].abs().max()) * 1.15

        def epanel(k, show_y):
            x = es[es["구분"] == k]
            b = alt.Chart(x).encode(y=alt.Y("type:N", sort=CK_TYPES, title=None,
                                            axis=alt.Axis(ticks=False, domain=False, labelFontWeight=600, labelFontSize=13) if show_y else None))
            tip = [alt.Tooltip("type:N", title="유형"), alt.Tooltip("mean_diff_pp:Q", title="평균 차이(%p)", format="+.3f"),
                   alt.Tooltip("placebo_p5:Q", title="우연 범위 하한", format="+.3f"),
                   alt.Tooltip("placebo_p95:Q", title="우연 범위 상한", format="+.3f"),
                   alt.Tooltip("placebo_pctile:Q", title="플라시보 백분위", format=".0f"),
                   alt.Tooltip("share_pos:Q", title="늘어난 결정 비율", format=".0%")]
            band = b.mark_bar(height=14, color="#e6e9ef", cornerRadius=7).encode(
                x=alt.X("placebo_p5:Q", title="결정 후 − 결정 전 순유입률(%p)", scale=alt.Scale(domain=[-elim, elim])),
                x2="placebo_p95:Q", tooltip=tip)
            dot = b.mark_circle(size=110, opacity=1, stroke="white", strokeWidth=1.5).encode(
                x="mean_diff_pp:Q", color=alt.condition("datum.밖", alt.value(NEG), alt.value(INK)), tooltip=tip)
            zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=AXIS).encode(x="x:Q")
            return alt.layer(zero, band, dot).properties(width=360, height=alt.Step(40), title=f"기준금리 {k}")

        show_chart(alt.hconcat(*[epanel(k, i == 0) for i, k in enumerate(kinds)], spacing=26), stretch=False)
        html('<div class="callout"><b>읽는 법</b>: 단기자금은 인상 뒤 늘고 인하 뒤 줄어드는 방향이었지만 회색 범위 안이었습니다. '
             '주황 점은 범위를 벗어난 경우로, 2022년 인상기 국내주식 순유입 감소처럼 같은 시기의 주식시장 흐름이 겹쳤을 수 있습니다. '
             '인상기 결정은 1~2개월 간격으로 이어져 전후 창이 서로 겹칩니다.</div>')
        note("결정일은 한국은행 기준금리가 바뀐 날(2020-03-17 ~ 2026-08-27). 2026-11-26 인상은 결정 후 20거래일이 지나지 않아 제외했습니다.")

    with card("lag"):
        head("03 · 시차", "금리 변화 몇 달 뒤에 자금이 움직였나",
             "유형별 월 순유입률과 'n개월 전의 최근 3개월 기준금리 변화'의 상관계수입니다. 두 계열 모두 선형 추세를 뺐습니다. "
             "오른쪽으로 갈수록 더 오래된 금리 변화와 비교합니다.")
        lg = LAG.copy()
        lg["시차"] = lg["lag"].astype(str) + "개월"
        lg["흰글씨"] = lg["r"].abs() > 0.4
        lorder = [f"{i}개월" for i in range(lg["lag"].max() + 1)]
        base = alt.Chart(lg).encode(
            x=alt.X("시차:N", sort=lorder, title=None, axis=alt.Axis(orient="top", labelAngle=0, ticks=False, domain=False, labelFontWeight=600)),
            y=alt.Y("type:N", sort=CK_TYPES, title=None, axis=alt.Axis(ticks=False, domain=False, labelFontWeight=600)))
        heat = base.mark_rect(cornerRadius=4, stroke="white", strokeWidth=2).encode(
            color=alt.Color("r:Q", scale=alt.Scale(domain=[-0.6, 0, 0.6], range=[NEG, "#f3f4f6", POS], interpolate="rgb"), legend=None),
            tooltip=[alt.Tooltip("type:N", title="유형"), alt.Tooltip("시차:N"), alt.Tooltip("r:Q", title="상관계수", format="+.2f"),
                     alt.Tooltip("n:Q", title="개월 수")])
        txt = base.mark_text(fontSize=11, fontWeight=600).encode(
            text=alt.Text("r:Q", format="+.2f"), color=alt.condition("datum.흰글씨", alt.value("white"), alt.value(INK)))
        show_chart((heat + txt).properties(height=alt.Step(34)))
        note("월 자료 68 ~ 80개월. 3개월 변화를 겹쳐 쓰고 자기상관이 있어 유의성 판단에는 쓰지 않았습니다. "
             "단기자금·채권은 시차가 길수록 양의 상관이 커지고, 해외주식·혼합은 음의 상관이 커집니다.")

# ---------------------------------------------------------------- 2. 운용사 라인업
elif page == "운용사 라인업":
    page_head("운용사 분석", "운용사 라인업", "운용사를 골라 시장 대비 유형 구성, 유형별 점유율, 국면별 순유입과 상품 목록을 확인합니다. 다른 운용사와 나란히 비교할 수 있습니다.")
    names = [m for m in MGRS.index if MGRS[m] > 0]
    with card("mgr_pick"):
        c1, c2 = st.columns(2)
        mgr = c1.selectbox("운용사", names, key=init("mgr", names, names[0]))
        copts = ["없음"] + [n for n in names if n != mgr]
        cmp_ = c2.selectbox("비교 운용사 (선택)", copts, key=init("cmp", copts, "없음"))
    sel = [mgr] + ([cmp_] if cmp_ != "없음" else [])

    mine = ALIVE[ALIVE["manager"] == mgr]
    f12 = L12.loc[L12["manager"] == mgr, "flow"].sum()
    kpis([("순자산", jo(mine["na_end"].sum(), 2), f"시장 점유율 {mine['na_end'].sum() / MKT_NA:.2%}", ""),
          ("순자산 순위", f"{names.index(mgr) + 1}<small>위</small>", f"운용사 {len(names)}곳 중", ""),
          ("상장 종목", f"{len(mine)}<small>개</small>", f"100억 원 미만 {(mine['na_end'] < 1e10).sum()}종목", ""),
          ("상위 3종목 순자산 비중", f"{mine['na_end'].nlargest(3).sum() / mine['na_end'].sum():.0%}",
           f"1위 {mine.loc[mine['na_end'].idxmax(), 'isu_nm']} {mine['na_end'].max() / mine['na_end'].sum():.0%}", ""),
          ("최근 12개월 추정 순유입", money(f12), f"시장 순유입의 {f12 / L12['flow'].sum():.1%}", "pos" if f12 >= 0 else "neg")])

    with card("mix"):
        head("구성", "유형 구성: 시장과 비교", "11월 말 순자산 기준 유형별 비중입니다.")
        rows = [("전체 ETF 시장", ALIVE)] + [(n, ALIVE[ALIVE["manager"] == n]) for n in sel]
        mix = pd.concat([d.groupby("type")["na_end"].sum().rename("na").reset_index().assign(대상=n) for n, d in rows])
        mix["비중"] = mix["na"] / mix.groupby("대상")["na"].transform("sum")
        mix["순서"] = mix["type"].map(TYPES.index)
        mix["라벨"] = np.where(mix["비중"] >= 0.07, (mix["비중"] * 100).round(0).astype(int).astype(str) + "%", "")
        base = alt.Chart(mix).encode(
            y=alt.Y("대상:N", sort=[n for n, _ in rows], title=None, axis=alt.Axis(ticks=False, domain=False, labelFontWeight=600, labelFontSize=13)),
            x=alt.X("비중:Q", stack="normalize", axis=None),
            order=alt.Order("순서:Q"))
        seg = base.mark_bar(stroke="white", strokeWidth=2, cornerRadius=3).encode(
            color=alt.Color("type:N", scale=alt.Scale(domain=TYPES, range=S), title=None),
            tooltip=[alt.Tooltip("대상:N"), alt.Tooltip("type:N", title="유형"),
                     alt.Tooltip("비중:Q", format=".1%"), alt.Tooltip("na:Q", title="순자산(원)", format=",.0f")])
        lab = alt.Chart(mix).transform_window(
            cum="sum(비중)", groupby=["대상"], sort=[alt.SortField("순서")]
        ).transform_calculate(mid="datum.cum - datum.비중 / 2").mark_text(color="white", fontSize=12, fontWeight=700).encode(
            y=alt.Y("대상:N", sort=[n for n, _ in rows]), x=alt.X("mid:Q", axis=None), text="라벨:N")
        show_chart((seg + lab).properties(height=alt.Step(52)))

    with card("pos"):
        head("위치", "유형별로 시장에서 차지하는 자리",
             "점유율은 그 유형 시장 순자산 대비 비중, 12개월 순유입은 2025-12 ~ 2026-11 추정 순유입입니다.")
        tb = []
        for t in TYPES:
            mk = ALIVE[ALIVE["type"] == t]
            row = {"유형": t, "시장 순자산(조)": round(mk["na_end"].sum() / 1e12, 1),
                   "시장 12개월 순유입(조)": round(L12.loc[L12["type"] == t, "flow"].sum() / 1e12, 1)}
            for n in sel:
                mn, sn = mk[mk["manager"] == n], short(n)
                row[f"{sn} 종목"] = len(mn)
                row[f"{sn} 순자산(억)"] = round(mn["na_end"].sum() / 1e8)
                row[f"{sn} 점유율"] = 100 * mn["na_end"].sum() / mk["na_end"].sum() if len(mk) else np.nan
                row[f"{sn} 12개월 순유입(억)"] = round(L12.loc[(L12["type"] == t) & (L12["manager"] == n), "flow"].sum() / 1e8)
            tb.append(row)
        tb = pd.DataFrame(tb)
        cfg = {"시장 순자산(조)": NUM(format="%.1f"), "시장 12개월 순유입(조)": NUM(format="%.1f")}
        for n in map(short, sel):
            cfg[f"{n} 점유율"] = st.column_config.ProgressColumn(f"{n} 점유율", format="%.1f%%", min_value=0, max_value=100)
            cfg[f"{n} 순자산(억)"] = NUM(format="localized")
            cfg[f"{n} 12개월 순유입(억)"] = NUM(format="localized")
            cfg[f"{n} 종목"] = NUM(width="small")
        st.dataframe(tb, hide_index=True, width="stretch", column_config=cfg, row_height=38)

    with card("share"):
        head("추이", "유형별 순자산 점유율 추이", "그 유형 전체 순자산 중 운용사 몫의 월말 추이입니다.")
        t2 = st.segmented_control("유형", TYPES, key=init("share_type", TYPES, "국내주식")) or "국내주식"
        g = M[M["type"] == t2].groupby(["month", "manager"], as_index=False)["na"].sum()
        g["점유율"] = g["na"] / g.groupby("month")["na"].transform("sum")
        g = g[g["manager"].isin(sel)]
        ln = alt.Chart(g).mark_line(strokeWidth=2.2).encode(
            x=alt.X("month:T", title=None, axis=alt.Axis(format="%Y", tickCount="year")),
            y=alt.Y("점유율:Q", axis=alt.Axis(format="%", tickCount=5), title=f"{t2} 순자산 점유율",
                    scale=alt.Scale(domain=[0, max(g["점유율"].max() * 1.2, 0.01)], nice=False)),
            color=alt.Color("manager:N", scale=alt.Scale(domain=sel, range=S[:len(sel)]), title=None),
            tooltip=[alt.Tooltip("manager:N", title="운용사"), alt.Tooltip("month:T", title="월", format="%Y-%m"),
                     alt.Tooltip("점유율:Q", format=".2%")])
        show_chart(alt.layer(phase_rects(), ln, phase_labels()).properties(height=280))

    with card("mgr_phase"):
        head("국면별", f"{mgr}의 국면별 순유입",
             "칸 안의 숫자는 그 국면의 추정 순유입 합계와 <b>운용사 순유입 점유율</b>입니다. 파란색은 순유입, 주황색은 순유출입니다.")
        q = MP[(MP["manager"] == mgr) & (MP["flow"].abs() >= 1e9)].copy()
        if len(q):
            q["그룹"] = q["grp"].map(lambda i: SUB_LABEL.get(i, i))
            tot = q.groupby("그룹")["flow"].apply(lambda s: s.abs().sum()).sort_values(ascending=False)
            q["조"] = q["flow"] / 1e12
            m_abs = max(q["조"].abs().max(), 0.01)
            q["라벨"] = q.apply(lambda r: money(r["flow"]) + (f" · {r['mgr_pos_share']:.0%}" if pd.notna(r["mgr_pos_share"]) else ""), axis=1)
            q["흰글씨"] = q["조"].abs() > m_abs * 0.55
            base = alt.Chart(q).encode(
                x=alt.X("phase:N", sort=PH_ORDER, title=None, scale=alt.Scale(domain=PH_ORDER),
                        axis=alt.Axis(orient="top", labelAngle=0, ticks=False, domain=False, labelFontWeight=600)),
                y=alt.Y("그룹:N", sort=list(tot.index), title=None, axis=alt.Axis(ticks=False, domain=False)))
            heat = base.mark_rect(cornerRadius=4, stroke="white", strokeWidth=2).encode(
                color=alt.Color("조:Q", scale=alt.Scale(domain=[-m_abs, 0, m_abs], range=[NEG, "#f3f4f6", POS], interpolate="rgb"), legend=None),
                tooltip=[alt.Tooltip("그룹:N"), alt.Tooltip("phase:N", title="국면"),
                         alt.Tooltip("조:Q", title="순유입(조)", format=",.3f"),
                         alt.Tooltip("mgr_pos_share:Q", title="운용사 순유입 점유율", format=".1%"),
                         alt.Tooltip("start_share:Q", title="국면 시작 순자산 점유율", format=".1%")])
            txt = base.mark_text(fontSize=11.5, fontWeight=600).encode(
                text="라벨:N", color=alt.condition("datum.흰글씨", alt.value("white"), alt.value(INK)))
            show_chart((heat + txt).properties(height=alt.Step(32)))
            html('<div class="callout"><b>운용사 순유입 점유율</b>: 운용사 안의 상품 유입·유출을 먼저 상계한 뒤, 그 국면·그 유형에서 '
                 '순유입이 양수인 운용사들의 합계 대비 몫입니다. 순유입 운용사가 적은 국면에서는 소액이어도 높게 나오니 순유입액과 함께 보세요. '
                 '절댓값 10억 원 미만은 생략했습니다.</div>')
        else:
            st.info("표시할 국면별 순유입이 없습니다.")

    with card("mgr_list"):
        head("상품", f"{mgr} 상품 목록", "순자산 큰 순서입니다. 열 이름을 누르면 정렬됩니다.")
        pl = mine.sort_values("na_end", ascending=False)[["isu_nm", "category", "first_seen", "na_end", "flow_12m"]].copy()
        pl["first_seen"] = pl["first_seen"].dt.strftime("%Y-%m-%d").replace("2020-01-02", "2020-01-02 이전")
        pl["na_end"] = (pl["na_end"] / 1e8).round()
        pl["flow_12m"] = (pl["flow_12m"].fillna(0) / 1e8).round()
        pl.columns = ["종목명", "유형", "상장일", "순자산(억)", "최근 12개월 순유입(억)"]
        st.dataframe(pl, hide_index=True, width="stretch", height=min(38 * len(pl) + 40, 480), row_height=38,
                     column_config={"순자산(억)": NUM(format="localized"), "최근 12개월 순유입(억)": NUM(format="localized"),
                                    "종목명": st.column_config.TextColumn(width="large")})
        note("상장일이 '2020-01-02 이전'이면 데이터 시작일 전에 상장한 상품입니다.")

# ---------------------------------------------------------------- 3. 순유입 요인 분해
elif page == "순유입 요인 분해":
    page_head("운용사 분석", "순유입 요인 분해",
              "운용사의 순유입을 시장 전체 성장, 유형 구성, 같은 유형 안의 점유로 나눕니다. "
              "금리 국면마다 수요가 몰린 유형에 라인업이 있었는지(구성), 그 유형 안에서 자금을 받아냈는지(점유)를 따로 봅니다.")
    ALL = "전체 기간"
    PERIODS = PH_ORDER + [ALL]
    EFF = {"mkt": "시장 효과", "mix": "구성 효과", "share": "점유 효과"}

    def dsum(period, by):
        d = DS if period == ALL else DS[DS["phase"] == period]
        return d.groupby(by)[["na0", "flow", "mkt", "mix", "share"]].sum()

    def rate(df, c):  # 월 순유입률 기준 %p: 구간 시작 순자산 합 대비
        return 100 * df[c] / df["na0"]

    with card("dec_how"):
        head("방법", "운용사 순유입 = 시장 효과 + 구성 효과 + 점유 효과")
        html("""<div class="guide" style="margin-top:14px">
          <div class="g"><div class="t"><span>①</span>시장 효과</div><div class="x">운용사 순자산이 ETF 시장 전체의 순유입률만큼 자금을 받았다면 들어왔을 금액. 운용사 크기에 비례합니다.</div></div>
          <div class="g"><div class="t"><span>②</span>구성 효과</div><div class="x">시장보다 순유입이 많았던 유형에 순자산을 얼마나 갖고 있었나. 양수면 그 국면 수요에 맞는 라인업이었다는 뜻입니다.</div></div>
          <div class="g"><div class="t"><span>③</span>점유 효과</div><div class="x">같은 유형 안에서 시장 평균보다 더 받았나. 상품 경쟁력, 신상품 출시, 보수 등이 여기에 나타납니다.</div></div>
        </div>""")
        note("매달 월초(국면이 바뀌는 달은 국면 시작일) 직전 순자산을 기준으로 계산해 국면별로 더했습니다. 유형은 단기자금·채권·커버드콜 세부를 나눈 20개 분석 그룹입니다. "
             "직전 순자산이 없는 새 그룹으로 들어온 순유입은 점유 효과에 넣었습니다. 순자산 대비 값은 월 순유입률 기준(%p)입니다.")

    with card("dec_all"):
        head("국면별 비교", "운용사별 구성 효과와 점유 효과",
             "국면을 고르면 그 국면 순자산 점유율 1% 이상인 운용사를 비교합니다. 순자산 대비(%p)로 보면 운용사 크기와 상관없이 비교할 수 있습니다.")
        c1, c2 = st.columns([3, 1.2])
        with c1:
            per = st.segmented_control("국면", PERIODS, key=init("dec_phase", PERIODS, PH_LABEL["저금리유지"])) or PH_LABEL["저금리유지"]
        with c2:
            unit = st.segmented_control("단위", ["순자산 대비", "금액"], key=init("dec_unit", ["순자산 대비", "금액"], "순자산 대비")) or "순자산 대비"
        a = dsum(per, "manager").drop(index="기타/미매핑", errors="ignore")
        a = a[a["na0"] / a["na0"].sum() >= 0.01].sort_values("na0", ascending=False)
        rows = []
        for m_, r_ in a.iterrows():
            for c in ("mix", "share"):
                v = rate(r_, c) if unit == "순자산 대비" else r_[c] / 1e12
                rows.append({"운용사": short(m_), "효과": EFF[c], "v": v, "금액": money(r_[c]), "pp": rate(r_, c),
                             "라벨": f"{v:+.2f}%p" if unit == "순자산 대비" else money(r_[c])})
        dd = pd.DataFrame(rows)
        order = [short(m_) for m_ in a.index]
        lim = max(dd["v"].abs().max(), 1e-9) * 1.35

        def panel(eff, show_y):
            x = dd[dd["효과"] == eff]
            base = alt.Chart(x).encode(
                y=alt.Y("운용사:N", sort=order, title=None,
                        axis=alt.Axis(ticks=False, domain=False, labelFontWeight=600, labelFontSize=13) if show_y else None),
                x=alt.X("v:Q", title=None, scale=alt.Scale(domain=[-lim, lim]),
                        axis=alt.Axis(grid=True, tickCount=5, labels=False)))
            bar = base.mark_bar(cornerRadiusEnd=4, height=16).encode(
                color=alt.condition("datum.v >= 0", alt.value(POS), alt.value(NEG)),
                tooltip=[alt.Tooltip("운용사:N"), alt.Tooltip("효과:N"), alt.Tooltip("금액:N"),
                         alt.Tooltip("pp:Q", title="순자산 대비(%p)", format="+.2f")])
            tp = base.transform_filter("datum.v >= 0").mark_text(
                fontSize=11.5, fontWeight=600, color=INK2, align="left", dx=6).encode(text="라벨:N")
            tn = base.transform_filter("datum.v < 0").mark_text(
                fontSize=11.5, fontWeight=600, color=INK2, align="right", dx=-6).encode(text="라벨:N")
            zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=AXIS).encode(x="x:Q")
            return alt.layer(bar, tp, tn, zero).properties(width=340, height=alt.Step(30), title=eff)

        show_chart(alt.hconcat(panel("구성 효과", True), panel("점유 효과", False), spacing=26), stretch=False)

        mk = dsum(per, "seg")
        mrate = 100 * mk["mkt"].sum() / mk["na0"].sum()
        best_mix, best_sh = a["mix"].idxmax(), a["share"].idxmax()
        worst_mix, worst_sh = a["mix"].idxmin(), a["share"].idxmin()
        html(f'<div class="callout"><b>{per}</b> · 시장 순유입률 월 <b>{mrate:.2f}%</b><br>'
             f'구성 효과 최대 <b>{short(best_mix)}</b> {money(a.loc[best_mix, "mix"])}, 최소 <b>{short(worst_mix)}</b> {money(a.loc[worst_mix, "mix"])}<br>'
             f'점유 효과 최대 <b>{short(best_sh)}</b> {money(a.loc[best_sh, "share"])}, 최소 <b>{short(worst_sh)}</b> {money(a.loc[worst_sh, "share"])}</div>')

        tb = pd.DataFrame({
            "운용사": [short(m_) for m_ in a.index],
            "순유입(억)": (a["flow"] / 1e8).round(),
            "월 순유입률(%)": rate(a, "flow").round(2),
            "시장 효과(%p)": rate(a, "mkt").round(2),
            "구성 효과(%p)": rate(a, "mix").round(2),
            "점유 효과(%p)": rate(a, "share").round(2),
            "구성 효과(억)": (a["mix"] / 1e8).round(),
            "점유 효과(억)": (a["share"] / 1e8).round(),
        })
        st.dataframe(tb, hide_index=True, width="stretch", row_height=36, column_config={
            c: NUM(format="localized") for c in ("순유입(억)", "구성 효과(억)", "점유 효과(억)")} | {
            c: NUM(format="%+.2f") for c in ("시장 효과(%p)", "구성 효과(%p)", "점유 효과(%p)")} | {
            "월 순유입률(%)": NUM(format="%.2f")})
        note("월 순유입률 = 시장 효과 + 구성 효과 + 점유 효과(반올림 차이 있음).")

    names = [m for m in MGRS.index if MGRS[m] > 0]
    with card("dec_pick"):
        c1, c2 = st.columns([1, 2])
        mgr = c1.selectbox("운용사", names, key=init("dec_mgr", names, names[0]))
        per2 = c2.segmented_control("국면", PERIODS, key=init("dec_phase2", PERIODS, ALL)) or ALL
    z = dsum(per2, "manager")
    zr = z.loc[mgr] if mgr in z.index else pd.Series(0.0, index=z.columns)
    pct = (lambda c: f"순자산 대비 {rate(zr, c):+.2f}%p") if zr["na0"] > 0 else (lambda c: "")
    kpis([("추정 순유입", money(zr["flow"]), per2, "pos" if zr["flow"] >= 0 else "neg"),
          ("시장 효과", money(zr["mkt"]), pct("mkt"), ""),
          ("구성 효과", money(zr["mix"]), pct("mix"), "pos" if zr["mix"] >= 0 else "neg"),
          ("점유 효과", money(zr["share"]), pct("share"), "pos" if zr["share"] >= 0 else "neg")])

    with card("dec_mgr"):
        head("국면별", f"{mgr}: 국면마다 어디서 더 받고 덜 받았나",
             "국면별 구성 효과와 점유 효과의 금액입니다. 파란색은 플러스, 주황색은 마이너스입니다. 시장 효과는 운용사 크기에 비례하는 몫이라 표에만 적었습니다.")
        ph = DS[DS["manager"] == mgr].groupby("phase")[["na0", "flow", "mkt", "mix", "share"]].sum().reindex(PH_ORDER).fillna(0)
        pl = ph[["mix", "share"]].rename(columns=EFF).reset_index(names="국면").melt("국면", var_name="효과", value_name="v")
        pl["조"] = pl["v"] / 1e12
        pl["금액"] = pl["v"].map(money)
        plim = max(pl["조"].abs().max(), 1e-6) * 1.1

        def ppanel(eff, show_y):
            x = pl[pl["효과"] == eff]
            bar = alt.Chart(x).mark_bar(cornerRadiusEnd=4, size=30).encode(
                x=alt.X("국면:N", sort=PH_ORDER, title=None, axis=alt.Axis(labelAngle=0, ticks=False, labelFontWeight=600)),
                y=alt.Y("조:Q", title="조 원" if show_y else None, scale=alt.Scale(domain=[-plim, plim]),
                        axis=alt.Axis(grid=True, tickCount=5, labels=show_y)),
                color=alt.condition("datum.v >= 0", alt.value(POS), alt.value(NEG)),
                tooltip=["국면:N", "효과:N", "금액:N"])
            zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=AXIS).encode(y="y:Q")
            return (bar + zero).properties(width=380, height=240, title=eff)

        show_chart(alt.hconcat(ppanel("구성 효과", True), ppanel("점유 효과", False), spacing=22), stretch=False)
        pt = pd.DataFrame({"국면": PH_ORDER, "순유입(억)": (ph["flow"] / 1e8).round().values,
                           "시장 효과(억)": (ph["mkt"] / 1e8).round().values,
                           "구성 효과(억)": (ph["mix"] / 1e8).round().values,
                           "점유 효과(억)": (ph["share"] / 1e8).round().values})
        st.dataframe(pt, hide_index=True, width="stretch", row_height=36,
                     column_config={c: NUM(format="localized") for c in pt.columns[1:]})

    with card("dec_grp"):
        head("유형별", f"{mgr} · {per2}: 효과를 만든 유형",
             "구성 효과와 점유 효과를 유형(분석 그룹)별로 나눈 값입니다. 절댓값이 큰 순서로 최대 10개를 보여줍니다.")
        d0 = DS if per2 == ALL else DS[DS["phase"] == per2]
        gg = d0[d0["manager"] == mgr].groupby("grp")[["mix", "share"]].sum()
        gg = gg[(gg.abs().max(axis=1) >= 1e9)]
        if len(gg):
            gg = gg.loc[gg.abs().sum(axis=1).sort_values(ascending=False).index[:10]]
            gg.index = [SUB_LABEL.get(i, i).replace(":", " ") for i in gg.index]
            gl = gg.rename(columns=EFF).reset_index(names="그룹").melt("그룹", var_name="효과", value_name="v")
            gl["조"] = gl["v"] / 1e12
            gl["금액"] = gl["v"].map(money)
            glim = max(gl["조"].abs().max(), 1e-6) * 1.1

            def gpanel(eff, show_y):
                x = gl[gl["효과"] == eff]
                return alt.Chart(x).mark_bar(cornerRadiusEnd=4, height=14).encode(
                    y=alt.Y("그룹:N", sort=list(gg.index), title=None,
                            axis=alt.Axis(ticks=False, domain=False, labelFontWeight=500) if show_y else None),
                    x=alt.X("조:Q", title="조 원", scale=alt.Scale(domain=[-glim, glim]), axis=alt.Axis(grid=True, tickCount=5)),
                    color=alt.condition("datum.v >= 0", alt.value(POS), alt.value(NEG)),
                    tooltip=["그룹:N", "효과:N", "금액:N"]
                ).properties(width=320, height=alt.Step(26), title=eff) + alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=AXIS).encode(x="x:Q")

            show_chart(alt.hconcat(gpanel("구성 효과", True), gpanel("점유 효과", False), spacing=26), stretch=False)
            html('<div class="callout"><b>읽는 법</b>: 구성 효과가 양수인 유형은 그 기간 시장 평균보다 빨리 자금이 들어온 유형에 순자산이 있었다는 뜻이고, '
                 '음수는 자금이 덜 들어오거나 빠진 유형에 순자산이 묶여 있었다는 뜻입니다. 점유 효과가 음수면 그 유형 안에서 시장 평균보다 덜 받은 것입니다. '
                 '절댓값 10억 원 미만은 생략했습니다.</div>')
        else:
            st.info("표시할 값이 없습니다.")

# ---------------------------------------------------------------- 4. 상품군 경쟁
elif page == "상품군 경쟁":
    page_head("상품군 분석", "상품군 경쟁", "상품군을 골라 운용사별로 쌓인 규모와 최근 유입을 비교하고, 신상품이 상장 후 얼마나 컸는지 봅니다.")
    GROUPS = {"머니마켓액티브": ("grp", "단기자금:머니마켓"), "커버드콜": ("category", "커버드콜"),
              "커버드콜: 국내기초": ("grp", "커버드콜:국내기초"), "커버드콜: 해외기초": ("grp", "커버드콜:해외기초"),
              "CD금리·KOFR": ("grp_in", ("단기자금:CD금리", "단기자금:KOFR")),
              "채권: 국내종합·단중기": ("grp", "채권:국내종합·단중기"), "채권: 국내장기": ("grp", "채권:국내장기"),
              "채권: 만기매칭": ("grp", "채권:만기매칭"), "해외주식": ("category", "해외주식"),
              "국내주식": ("category", "국내주식"), "혼합·자산배분": ("category", "혼합·자산배분")}
    with card("grp_pick"):
        gname = st.selectbox("상품군", list(GROUPS), key=init("grp", list(GROUPS), list(GROUPS)[0]))
    col, val = GROUPS[gname]
    gp = P[P["grp"].isin(val)] if col == "grp_in" else P[P[col] == val]
    ga = gp[gp["na_end"] > 0]
    top3 = ga["na_end"].nlargest(3).sum() / ga["na_end"].sum() if len(ga) else np.nan
    g12 = gp["flow_12m"].fillna(0).sum()
    kpis([("순자산", jo(ga["na_end"].sum()), f"ETF 시장의 {ga['na_end'].sum() / MKT_NA:.1%}", ""),
          ("상장 종목", f"{len(ga)}<small>개</small>", f"운용사 {ga['manager'].nunique()}곳", ""),
          ("최근 12개월 추정 순유입", money(g12), "2025-12 ~ 2026-11", "pos" if g12 >= 0 else "neg"),
          ("상위 3종목 순자산 비중", f"{top3:.0%}", "높을수록 소수 상품에 집중", "")])

    with card("grp_share"):
        head("경쟁 구도", "운용사별 몫: 쌓인 규모와 최근 유입",
             "파란 막대는 11월 말 순자산 점유율, 주황 막대는 최근 12개월 <b>상품 순유입 점유율</b>입니다. 주황이 파랑보다 길면 기존 규모보다 최근 유입을 많이 받았다는 뜻입니다.")
        pos = gp.assign(pos=gp["flow_12m"].fillna(0).clip(lower=0))
        sh = pd.DataFrame({
            "순자산 점유율": ga.groupby("manager")["na_end"].sum() / ga["na_end"].sum(),
            "상품 순유입 점유율(최근 12개월)": pos.groupby("manager")["pos"].sum() / max(pos["pos"].sum(), 1),
        }).fillna(0)
        sh = sh[(sh.max(axis=1) >= 0.01)].sort_values("순자산 점유율", ascending=False)
        shl = sh.reset_index(names="운용사").melt("운용사", var_name="지표", value_name="몫")
        ch = alt.Chart(shl).mark_bar(cornerRadiusEnd=3).encode(
            y=alt.Y("운용사:N", sort=list(sh.index), title=None, axis=alt.Axis(ticks=False, domain=False, labelFontWeight=500)),
            yOffset=alt.YOffset("지표:N", sort=list(sh.columns)),
            x=alt.X("몫:Q", axis=alt.Axis(format="%", tickCount=5, grid=True), title=None),
            color=alt.Color("지표:N", sort=list(sh.columns), scale=alt.Scale(range=[S[0], S[1]]), title=None),
            tooltip=["운용사:N", "지표:N", alt.Tooltip("몫:Q", format=".1%")])
        show_chart(ch.properties(height=alt.Step(13)))
        note("상품 순유입 점유율 = 상품별 최근 12개월 순유입에서 음수를 0으로 둔 뒤, 양의 값 합계 대비 몫(같은 회사 안의 유출과 상계하지 않음). 두 지표 모두 1% 미만인 운용사는 생략했습니다.")

    amg = {"머니마켓액티브": "단기자금:머니마켓", "커버드콜": "커버드콜"}.get(gname)
    with card("age"):
        head("신상품", "신상품은 상장 후 얼마나 컸나",
             "11월 말 하루 기준으로 비교하면 최근 상장 상품일수록 기간이 짧아 불리합니다. 그래서 상장 후 같은 기간 동안 추가로 들어온 자금끼리 비교했습니다. 첫날 설정분은 상장 준비 단계에서 정해지므로 뺐습니다.")
        if amg is None:
            st.info("이 비교는 머니마켓액티브와 커버드콜에서만 계산했습니다. 위에서 둘 중 하나를 고르세요.")
        else:
            days = st.segmented_control("상장 후 기간", [90, 180], format_func=lambda d: f"{d}일 시점", key=init("age_days", [90, 180], 90)) or 90
            a = AM[(AM["group"] == amg) & (AM["days"] == days)].copy()
            ORD = ["삼성·미래에셋", "그 외 운용사"]
            a["구분"] = np.where(a["manager"].isin(TOP2), ORD[0], ORD[1])
            a["순자산(억)"] = a["na"] / 1e8
            a["첫날 순자산(억)"] = a["na0"] / 1e8
            a["추가 순유입(억)"] = a["flow"] / 1e8
            dots = alt.Chart(a).mark_circle(size=90, opacity=0.9, stroke="white", strokeWidth=1.5).encode(
                x=alt.X("추가 순유입(억):Q", scale=alt.Scale(type="symlog", constant=100),
                        title=f"상장 후 {days}일 추가 순유입(억 원, 첫날 설정분 제외, 로그형 눈금)",
                        axis=alt.Axis(values=[-1000, 0, 100, 300, 1000, 3000, 10000, 30000], format=",", grid=True)),
                y=alt.Y("구분:N", sort=ORD, title=None, axis=alt.Axis(ticks=False, domain=False, labelFontWeight=600, labelFontSize=13)),
                yOffset=alt.YOffset("jit:Q", scale=alt.Scale(domain=[-1, 1])),
                color=alt.Color("구분:N", scale=alt.Scale(domain=ORD, range=["#9aa5b5", S[0]]), legend=None),
                tooltip=[alt.Tooltip("isu_nm:N", title="종목"), alt.Tooltip("manager:N", title="운용사"),
                         alt.Tooltip("first_seen:N", title="상장일"), alt.Tooltip("첫날 순자산(억):Q", format=",.0f"),
                         alt.Tooltip("추가 순유입(억):Q", format=",.0f"), alt.Tooltip("순자산(억):Q", title=f"{days}일 시점 순자산(억)", format=",.0f")],
            ).transform_calculate(jit="sin(datum.na) * 0.7")
            rule = alt.Chart(pd.DataFrame({"x": [1000]})).mark_rule(color=NEG, strokeDash=[4, 3], strokeWidth=1.2).encode(x="x:Q")
            rlab = alt.Chart(pd.DataFrame({"x": [1000], "t": ["1,000억"]})).mark_text(
                color=NEG, fontSize=11.5, fontWeight=600, align="left", dx=5, baseline="top").encode(x="x:Q", y=alt.value(2), text="t:N")
            med = a.groupby("구분", as_index=False)["추가 순유입(억)"].median()
            medm = alt.Chart(med).mark_tick(color=INK, thickness=2.5, size=46).encode(
                x="추가 순유입(억):Q", y=alt.Y("구분:N", sort=ORD),
                tooltip=[alt.Tooltip("구분:N"), alt.Tooltip("추가 순유입(억):Q", title="중앙값(억)", format=",.0f")])
            show_chart(alt.layer(rule, rlab, dots, medm).properties(height=alt.Step(110)))
            sm = a.groupby(["구분", "launch_year"]).agg(n=("flow", "size"), med=("추가 순유입(억)", "median"),
                                                     hit=("flow", lambda s: int((s >= 1e11).sum()))).reset_index()
            sm["비율"] = 100 * sm["hit"] / sm["n"]
            sm["launch_year"] = sm["launch_year"].astype(int).astype(str)
            sm["med"] = sm["med"].round()
            sm.columns = ["구분", "상장 연도", "상품 수", "추가 순유입 중앙값(억)", "1,000억 이상", "1,000억 이상 비율"]
            st.dataframe(sm, hide_index=True, width="stretch", row_height=38, column_config={
                "추가 순유입 중앙값(억)": NUM(format="localized"),
                "1,000억 이상 비율": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100)})
            note(f"2024년 이후 상장해 {days}일이 지난 상품만. 추가 순유입은 상장좌수 변화로 추정했고 첫날 설정분은 뺐습니다. "
                 "검은 세로 막대는 중앙값, 주황 점선은 1,000억 원입니다. 점에 마우스를 올리면 첫날 순자산과 그 시점 순자산도 볼 수 있습니다.")

    with card("grp_list"):
        head("상품", f"{gname} 상품 목록", "순자산 큰 순서입니다. 열 이름을 누르면 정렬됩니다.")
        gl = ga.sort_values("na_end", ascending=False)[["isu_nm", "manager", "first_seen", "na_end", "flow_12m"]].copy()
        gl["first_seen"] = gl["first_seen"].dt.strftime("%Y-%m-%d").replace("2020-01-02", "2020-01-02 이전")
        gl["na_end"] = (gl["na_end"] / 1e8).round()
        gl["flow_12m"] = (gl["flow_12m"].fillna(0) / 1e8).round()
        gl.columns = ["종목명", "운용사", "상장일", "순자산(억)", "최근 12개월 순유입(억)"]
        st.dataframe(gl, hide_index=True, width="stretch", height=min(38 * len(gl) + 40, 440), row_height=38,
                     column_config={"순자산(억)": NUM(format="localized"), "최근 12개월 순유입(억)": NUM(format="localized"),
                                    "종목명": st.column_config.TextColumn(width="large")})

# ---------------------------------------------------------------- 4. 방법과 한계
elif page == "방법과 한계":
    page_head("참고", "방법과 한계", "자료, 지표 정의, 금리 국면 구분과 해석할 때 주의할 점입니다.")
    with card("data"):
        head("데이터", "자료와 정의")
        ph_rows = "".join(f"<div class='k'>{v}</div><div>{s} ~ {e}</div>" for _, v, s, e in PHASES)
        html(f"""<div class="defs" style="margin-top:16px">
          <div class="k">자료</div><div>한국거래소 KRX OPEN API ETF 일별매매정보(2020-01-02 ~ 2026-11-30), 한국은행 ECOS 기준금리·CD91·KOFR.
            운용사는 ETF 브랜드(KODEX, TIGER 등)로 매핑했습니다.</div>
          <div class="k">추정 순유입</div><div>전일 대비 상장좌수 변화 × 당일 NAV. 상장 기간 중 상장좌수 변화로 추정한 순유입이며,
            상장 첫날 설정분과 만기 상환액은 제외합니다.</div>
          <div class="k">시장 규모 대비<br>월 순유입률</div><div>국면 월평균 순유입 ÷ 국면 평균 월말 시장 순자산. 월 수는 국면이 걸친 달력 월 수입니다.
            시장이 8배 커져 금액 비교는 뒤 국면을 과장하므로 비율을 씁니다.</div>
          <div class="k">운용사 순유입 점유율</div><div>운용사 안의 상품 유입·유출을 먼저 상계한 뒤, 그 국면·그 유형에서 순유입이 양수인 운용사들의 합계 대비 몫.</div>
          <div class="k">상품 순유입 점유율</div><div>상품별 순유입에서 음수를 0으로 둔 뒤, 양의 값 합계 대비 몫. 같은 회사 안의 유출과 상계하지 않으므로 위 지표와 분모가 다릅니다.</div>
          <div class="k">순유입 요인 분해</div><div>운용사 순유입 = 시장 효과 + 구성 효과 + 점유 효과. 매달(국면 경계에서 자른 달력 월) 직전 거래일 순자산 기준으로
            시장 효과 = 순자산 × 시장 순유입률, 구성 효과 = Σ 그룹 순자산 × (그룹 순유입률 − 시장 순유입률), 점유 효과 = 순유입 − Σ 그룹 순자산 × 그룹 순유입률.
            그룹은 20개 분석 그룹이고, 직전 순자산이 없는 새 그룹으로의 순유입은 점유 효과에 넣었습니다.</div>
          <div class="k">신상품 효과</div><div>상장 후 3·6·12개월 안의 순유입을 빼고 국면별 순유입률을 다시 계산했습니다(분모는 같음). 2020-01-02 이전 상장 종목은 상장일을 알 수 없어 기존 상품으로 둡니다. 국면 안 신상품 몫은 그 국면 안에 상장한 상품의 순유입 ÷ 국면 전체 순유입입니다.</div>
          <div class="k">유형 분류</div><div>종목명 규칙으로 정했습니다. 채권 세부(만기매칭·국내장기·해외·국내종합·단중기)와
            커버드콜 세부(국내기초·해외기초·채권형)도 종목명 규칙입니다.</div>
        </div>""")
    c1, c2 = st.columns(2)
    with c1:
        with card("phases"):
            head("금리 국면", "기준금리 변경일 기준")
            html(f'<div class="defs" style="grid-template-columns:120px 1fr;margin-top:16px">{ph_rows}</div>')
    with c2:
        with card("limits"):
            head("한계", "해석할 때 주의할 점")
            html("""<div class="defs" style="grid-template-columns:28px 1fr;margin-top:16px">
              <div class="k">1</div><div>추정 순유입은 실제 설정·환매 자료와 다를 수 있습니다.</div>
              <div class="k">2</div><div>금리와의 관계는 월별 자료로 본 기술통계입니다. 회귀에 주식시장 수익률과 시간 추세를 넣었지만 투자자 구성 변화 같은 다른 요인은 통제하지 못했고 인과관계도 아닙니다. 특히 고금리 유지기 유입의 4분의 3이 그 시기 신상품으로 들어가, 금리 수준의 영향과 신상품 공급의 영향을 이 자료로는 가를 수 없습니다(금리 국면별 수요 04).</div>
              <div class="k">3</div><div>재인상기는 5개월(2026-07-16 ~ 11-30)뿐입니다. 국면 월 수는 걸친 달력 월로 셌는데, 실제 일수로 나눠도
                값이 5~8% 커질 뿐 단기자금·채권의 정점(고금리 유지)과 국면 순서는 같았습니다.</div>
              <div class="k">4</div><div>집계 자료라 투자자가 어느 상품에서 어느 상품으로 옮겼는지는 알 수 없습니다.</div>
              <div class="k">5</div><div>일부 종목은 분류가 애매합니다(한국·해외 혼합 테마, 해외 기업 밸류체인 등은 국내주식으로 남김).</div>
            </div>""")

write_link(page)
html(f'<div class="foot">자료: 한국거래소 KRX OPEN API, 한국은행 ECOS · 데이터 기준일 {END}<br>'
     '분석 코드: src/analysis_01_market.py, src/analysis_02_capture.py, src/analysis_03_rate_check.py, src/analysis_04_supply.py, src/export_app.py(요인 분해 자료), app/app.py</div>')
