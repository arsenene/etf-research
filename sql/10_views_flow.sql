-- 일별 순유입 추정
--   순유입     = (오늘 상장좌수 - 전일 상장좌수) × 오늘 NAV
--   가격 효과  = 순자산 변화 - 순유입
-- 종목별 첫 거래일은 전일 값이 없어 NULL → 상장 시드·LP 초기 설정분이 자연히 제외된다.
CREATE OR REPLACE VIEW v_etf_flow_daily AS
SELECT
    d.bas_dd,
    d.isu_cd,
    d.nav,
    d.list_shrs,
    d.net_asset,
    d.list_shrs - LAG(d.list_shrs) OVER w                    AS d_shrs,
    (d.list_shrs - LAG(d.list_shrs) OVER w) * d.nav          AS net_flow,
    d.net_asset - LAG(d.net_asset) OVER w                    AS d_net_asset,
    (d.net_asset - LAG(d.net_asset) OVER w)
      - (d.list_shrs - LAG(d.list_shrs) OVER w) * d.nav      AS price_effect
FROM fact_etf_daily d
WINDOW w AS (PARTITION BY d.isu_cd ORDER BY d.bas_dd);

-- 운용사·유형별 일별 순유입
CREATE OR REPLACE VIEW v_flow_by_manager AS
SELECT
    f.bas_dd,
    COALESCE(b.manager, '기타/미매핑') AS manager,
    e.category,
    e.sub_category,
    SUM(f.net_flow)  AS net_flow,
    SUM(f.net_asset) AS net_asset
FROM v_etf_flow_daily f
JOIN dim_etf e        ON e.isu_cd = f.isu_cd
LEFT JOIN dim_brand b ON b.brand  = e.brand
GROUP BY 1, 2, 3, 4;
