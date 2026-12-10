-- 월별 집계: 순유입 합계 + 월말 순자산 (운용사·유형·세부유형 단위)
CREATE OR REPLACE VIEW v_monthly AS
WITH month_end AS (
    SELECT DATE_TRUNC('month', bas_dd)::date AS month, MAX(bas_dd) AS last_dd
    FROM fact_etf_daily
    GROUP BY 1
),
flow AS (
    SELECT DATE_TRUNC('month', f.bas_dd)::date AS month, f.isu_cd, SUM(f.net_flow) AS net_flow
    FROM v_etf_flow_daily f
    GROUP BY 1, 2
),
na AS (
    SELECT m.month, d.isu_cd, d.net_asset
    FROM month_end m
    JOIN fact_etf_daily d ON d.bas_dd = m.last_dd
)
SELECT
    COALESCE(na.month, flow.month)          AS month,
    e.isu_cd,
    e.isu_nm,
    COALESCE(b.manager, '기타/미매핑')       AS manager,
    e.category,
    e.sub_category,
    COALESCE(flow.net_flow, 0)              AS net_flow,
    COALESCE(na.net_asset, 0)               AS net_asset
FROM na
FULL JOIN flow ON flow.month = na.month AND flow.isu_cd = na.isu_cd
JOIN dim_etf e        ON e.isu_cd = COALESCE(na.isu_cd, flow.isu_cd)
LEFT JOIN dim_brand b ON b.brand  = e.brand;

-- 금리 월평균 (일별 지표는 평균, 월별 지표는 그대로)
CREATE OR REPLACE VIEW v_rate_monthly AS
SELECT DATE_TRUNC('month', bas_dd)::date AS month, series, AVG(value) AS value
FROM fact_rate
GROUP BY 1, 2;
