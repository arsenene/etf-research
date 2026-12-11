# 금리 국면별 국내 ETF 수요 변화와 운용사 라인업 분석

> 금리 국면이 바뀔 때 국내 ETF 자금은 어떤 상품 유형으로 움직였고, 각 운용사의 라인업은 그 변화를 얼마나 받아냈나?

## 앱
`streamlit run app/app.py` — 금리 국면별 유형 순유입률, 운용사별 라인업 비교, 금리 관계 점검(회귀·결정일 전후·시차), 신상품 효과(상장 직후 유입을 뺀 순유입률), 운용사 순유입 요인 분해(시장·구성·점유 효과), 상품군 경쟁 구도를 볼 수 있습니다.
앱은 `app/data/`의 집계 파일만 읽으므로 DB 없이 실행됩니다.

## 데이터
- 한국거래소 KRX OPEN API: ETF 일별매매정보 (2020-01 ~ 2026-11)
- 한국은행 ECOS: 기준금리, 콜, KOFR, CD91, CP91, MMF, CMA, 예금금리
- 추정 순유입 = 상장좌수 변화 × 당일 NAV. 상장 기간 중 상장좌수 변화로 추정한 순유입이며, 상장 첫날 설정분과 만기 상환액은 제외

## 금리 국면 (기준금리 변경일 기준)
| 국면 | 기간 |
|---|---|
| 초저금리 | 2020-03-17 ~ 2021-08-25 |
| 인상기 | 2021-08-26 ~ 2023-01-12 |
| 고금리 유지 | 2023-01-13 ~ 2024-10-10 |
| 인하기 | 2024-10-11 ~ 2025-05-28 |
| 인하 후 동결 | 2025-05-29 ~ 2026-07-15 |
| 재인상기 | 2026-07-16 ~ 2026-11-30 |

## 구조
```
config.py / setup_db.py      설정, DB 생성 (.env의 PG_DB=etf_research)
sql/                         스키마, 브랜드→운용사, 순유입 뷰, 유형 분류, 월별 뷰
src/                         KRX·ECOS·투자자별 수집과 적재, 총보수
src/analysis_01_market.py    1부: 금리 국면별 유형 순유입률, 상관 → data/processed/part1_*.csv
src/analysis_02_capture.py   2부: 운용사·상품별 순유입 점유율, 상품 나이를 맞춘 비교 → data/processed/part2_*.csv
src/analysis_03_rate_check.py 3부: 회귀(Newey-West), 기준금리 결정일 전후·플라시보, 시차 상관 → data/processed/part3_*.csv
src/analysis_04_supply.py    4부: 상장 후 3·6·12개월 유입을 뺀 국면별 순유입률, 국면 안 신상품 몫, 회귀 재계산 → data/processed/part4_*.csv
src/export_app.py            앱용 집계 파일 내보내기 → app/data/*.csv
app/app.py                   공개 앱
```

## 다시 만들기
```
python src/analysis_01_market.py
python src/analysis_02_capture.py
python src/analysis_03_rate_check.py
python src/analysis_04_supply.py
python src/export_app.py
streamlit run app/app.py
```

## 한계
- 추정 순유입은 실제 설정·환매 자료와 다를 수 있습니다.
- 금리와의 관계는 월별 자료로 본 기술통계입니다. 회귀에 주식시장 수익률과 시간 추세를 넣었지만 다른 요인은 통제하지 못했고 인과관계도 아닙니다. 고금리 유지기 채권·단기자금 유입의 약 4분의 3이 그 시기 신상품으로 들어가, 금리 수준의 영향과 신상품 공급의 영향을 가를 수 없습니다.
- 유형·세부 유형 분류는 종목명 규칙입니다(`sql/20_classify.sql`, 분석 스크립트의 `GRP`).
