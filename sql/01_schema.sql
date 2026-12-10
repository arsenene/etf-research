-- ETF 브랜드 → 운용사 매핑 (브랜드명 변경 이력 포함)
CREATE TABLE IF NOT EXISTS dim_brand (
    brand        TEXT PRIMARY KEY,      -- 종목명 앞부분 (KODEX, TIGER, ...)
    manager      TEXT NOT NULL,         -- 운용사
    note         TEXT
);

-- ETF 마스터
CREATE TABLE IF NOT EXISTS dim_etf (
    isu_cd          TEXT PRIMARY KEY,   -- 종목코드
    isu_nm          TEXT,               -- 최근 종목명
    brand           TEXT,               -- 종목명에서 추출한 브랜드
    underlying_idx  TEXT,               -- 기초지수명
    category        TEXT,               -- 분석용 유형 (단기자금, 국내주식, 채권 ...)
    sub_category    TEXT,               -- 단기자금 세부 (CD, KOFR, 머니마켓액티브 ...)
    total_fee_bp    NUMERIC,            -- 총보수 (bp, 수기 입력)
    first_seen      DATE,               -- 수집 기간 내 첫 거래일 (상장일 근사)
    last_seen       DATE
);

-- ETF 일별 데이터 (KRX OPEN API: ETF 일별매매정보)
-- 최적화 시연을 위해 PK 외 보조 인덱스는 처음에 만들지 않는다.
CREATE TABLE IF NOT EXISTS fact_etf_daily (
    bas_dd      DATE    NOT NULL,
    isu_cd      TEXT    NOT NULL,
    close_prc   NUMERIC,
    nav         NUMERIC,
    open_prc    NUMERIC,
    high_prc    NUMERIC,
    low_prc     NUMERIC,
    trd_vol     BIGINT,
    trd_val     BIGINT,                 -- 거래대금 (원)
    mktcap      BIGINT,                 -- 시가총액 (원)
    net_asset   BIGINT,                 -- 순자산총액 (원)
    list_shrs   BIGINT,                 -- 상장좌수
    PRIMARY KEY (bas_dd, isu_cd)
);

-- ETF 투자자별 거래실적 (정보데이터시스템 CSV, 파킹형 종목만)
CREATE TABLE IF NOT EXISTS fact_etf_investor (
    bas_dd      DATE    NOT NULL,
    isu_cd      TEXT    NOT NULL,
    investor    TEXT    NOT NULL,       -- 개인, 외국인, 금융투자, 연기금, 기타법인 ...
    buy_val     BIGINT,
    sell_val    BIGINT,
    net_val     BIGINT,
    PRIMARY KEY (bas_dd, isu_cd, investor)
);

-- 금리 (ECOS). 월별 지표는 해당 월 1일로 저장
CREATE TABLE IF NOT EXISTS fact_rate (
    bas_dd      DATE    NOT NULL,
    series      TEXT    NOT NULL,       -- base_rate, cd91, kofr, deposit_new ...
    cycle       CHAR(1) NOT NULL,       -- D / M
    value       NUMERIC,
    PRIMARY KEY (series, bas_dd)
);
