-- 브랜드 → 운용사 매핑. 변경 전 브랜드도 같은 운용사로 묶는다.
-- 변경 시점과 누락 브랜드는 데이터 적재 후 dim_etf.brand 미매핑 목록으로 점검한다.
INSERT INTO dim_brand (brand, manager, note) VALUES
    ('KODEX',     '삼성자산운용',          NULL),
    ('KoAct',     '삼성액티브자산운용',    '삼성자산운용과 별도 법인'),
    ('TIGER',     '미래에셋자산운용',      NULL),
    ('ACE',       '한국투자신탁운용',      '구 KINDEX'),
    ('KINDEX',    '한국투자신탁운용',      '현 ACE'),
    ('RISE',      'KB자산운용',            '구 KBSTAR'),
    ('KBSTAR',    'KB자산운용',            '현 RISE'),
    ('SOL',       '신한자산운용',          NULL),
    ('PLUS',      '한화자산운용',          '구 ARIRANG'),
    ('ARIRANG',   '한화자산운용',          '현 PLUS'),
    ('KIWOOM',    '키움투자자산운용',      '구 KOSEF'),
    ('KOSEF',     '키움투자자산운용',      '현 KIWOOM'),
    ('HANARO',    'NH-Amundi자산운용',     NULL),
    ('TIMEFOLIO', '타임폴리오자산운용',    NULL),
    ('WON',       '우리자산운용',          NULL),
    ('1Q',        '하나자산운용',          NULL),
    ('BNK',       'BNK자산운용',           NULL),
    ('TRUSTON',   '트러스톤자산운용',      NULL)
ON CONFLICT (brand) DO UPDATE SET manager = EXCLUDED.manager, note = EXCLUDED.note;
