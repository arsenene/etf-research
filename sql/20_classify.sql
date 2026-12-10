-- ETF 유형 분류 (종목명 + 기초지수 규칙 기반). 위에서부터 먼저 걸리는 규칙이 우선.
-- 데이터 적재 후 실행: psql -f sql/20_classify.sql  (setup_db.py 도 순서대로 적용)
-- 주의: 짧은 키워드는 다른 단어 안에 걸린다 ('채'→채굴, '국고'→미국고배당, '인프라'→AI전력인프라).
--       키워드를 추가할 때는 python src/q.py 로 걸리는 종목명을 먼저 확인할 것.
UPDATE dim_etf e SET (category, sub_category) = (
    SELECT c.category, c.sub_category FROM (
        SELECT
            CASE
                WHEN n ~ '레버리지|인버스|2X|합성 2X' THEN '레버리지·인버스'
                WHEN n ~ '커버드콜|콜매도|BuyWrite|위클리고정|데일리고정|프리미엄'
                  OR i ~ '커버드콜|Covered Call|BuyWrite|Premium' THEN '커버드콜'
                WHEN n ~ 'SOFR|미국달러단기|미국머니마켓|미국초단기|엔화초단기|달러단기' THEN '외화단기자금'
                WHEN n ~ '머니마켓|MMF|단기자금|CD금리|CD1년|KOFR|콜금리|초단기|단기채|단기통안|통안채|단기금융채|단기특수은행채|단기국공채|단기변동금리|국공채머니마켓|전단채|단기유동성'
                  THEN '단기자금'
                WHEN n ~ '채권혼합|혼합|TDF|TRF|자산배분|밸런스|멀티에셋' THEN '혼합·자산배분'
                -- '채'는 채굴(금채굴기업)을 빼고, '국고'는 국고채가 '채'로 잡히므로 쓰지 않는다
                WHEN (n ~ '채|크레딧|금리|TIPS|MBS|WGBI|하이일드|우선증권') AND n !~ '채굴' THEN '채권'
                WHEN n ~ '달러선물|엔선물|위안선물' THEN '통화'
                -- 원유·천연가스 '기업/밸류체인/인프라'는 에너지 주식 ETF라 원자재에서 뺀다
                WHEN n ~ '골드|금현물|국제금|금선물|은선물|금액티브|은액티브|원유|WTI|구리|원자재|농산물|콩선물|금속선물|천연가스|금은|팔라듐|탄소배출권'
                  AND n !~ '기업|밸류체인|인프라'
                  THEN '원자재'
                -- '인프라' 단독은 AI·전력 인프라 주식 테마와 겹쳐서 상장 인프라 지수(S&P 글로벌인프라)만 넣는다
                WHEN n ~ '리츠|REITs|부동산|리얼티|글로벌인프라' THEN '리츠·인프라'
                -- 'MSCI'·'다우존스'·'S&P'·'글로벌' 같은 단어가 붙어도 한국 주식 지수면 국내주식
                WHEN n ~* 'MSCI Korea|코리아|S&P코리아|코스닥글로벌|K-글로벌' THEN '국내주식'
                WHEN n ~ '미국|나스닥|S&P|중국|차이나|항셍|일본|인도|베트남|유럽|유로스탁스|아시아|글로벌|선진|신흥|대만|독일|MSCI|필라델피아|다우존스|테슬라|엔비디아|애플|마이크로소프트|아마존|구글|알파벳|팔란티어|버크셔|심천|차이넥스트|월드|선진국|라틴|브라질|멕시코|인도네시아|호주|캐나다|영국|프랑스|사우디'
                  THEN '해외주식'
                ELSE '국내주식'
            END AS category,
            CASE
                WHEN n ~ 'SOFR|미국달러단기|미국머니마켓|미국초단기|엔화초단기|달러단기' THEN NULL
                WHEN n ~ '머니마켓|MMF|단기자금' THEN '머니마켓'
                WHEN n ~ 'CD금리|CD1년' THEN 'CD금리'
                WHEN n ~ 'KOFR|콜금리' THEN 'KOFR'
                WHEN n ~ '초단기|단기채|단기통안|통안채|단기금융채|단기특수은행채|단기국공채|단기변동금리|전단채' THEN '단기채'
            END AS sub_category
        FROM (SELECT e.isu_nm AS n, COALESCE(e.underlying_idx, '') AS i) x
    ) c
);

-- 단기자금이 아닌 종목의 세부유형은 비운다
UPDATE dim_etf SET sub_category = NULL WHERE category <> '단기자금';
