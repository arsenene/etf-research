"""data/raw/krx_api/etf_daily/*.json → fact_etf_daily, dim_etf 적재 (재실행해도 중복 없음)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import KRX_API_DIR, connect  # noqa: E402

# KRX 응답 필드 → 테이블 컬럼. 첫 실행 때 누락 필드가 있으면 경고를 출력한다.
FIELDS = {
    "TDD_CLSPRC": "close_prc",
    "NAV": "nav",
    "TDD_OPNPRC": "open_prc",
    "TDD_HGPRC": "high_prc",
    "TDD_LWPRC": "low_prc",
    "ACC_TRDVOL": "trd_vol",
    "ACC_TRDVAL": "trd_val",
    "MKTCAP": "mktcap",
    "INVSTASST_NETASST_TOTAMT": "net_asset",
    "LIST_SHRS": "list_shrs",
}
COLS = ["bas_dd", "isu_cd", *FIELDS.values()]


def num(v):
    if v is None:
        return None
    v = str(v).replace(",", "").strip()
    return None if v in ("", "-") else v


def rows_from(path: Path, warned: set):
    for r in json.loads(path.read_text(encoding="utf-8")).get("OutBlock_1", []):
        # KRX API는 휴장일에도 상장좌수만 채운 행을 내려준다 → 종가가 없으면 휴장일로 보고 제외
        if num(r.get("TDD_CLSPRC")) is None:
            continue
        missing = [k for k in FIELDS if k not in r]
        if missing and not warned:
            print(f"[경고] 응답에 없는 필드: {missing} → 해당 컬럼은 NULL")
            print(f"       실제 필드: {list(r.keys())}")
            warned.add(1)
        day = r["BAS_DD"]
        yield (
            f"{day[:4]}-{day[4:6]}-{day[6:]}",
            r["ISU_CD"],
            *(num(r.get(k)) for k in FIELDS),
        ), (r["ISU_CD"], r.get("ISU_NM"), r.get("IDX_IND_NM"), day)


def main():
    files = sorted(KRX_API_DIR.glob("*.json"))
    if not files:
        raise SystemExit(f"파일 없음: {KRX_API_DIR}")

    warned, master = set(), {}
    with connect() as conn, conn.cursor() as cur:
        cur.execute(
            "CREATE TEMP TABLE stg (LIKE fact_etf_daily INCLUDING DEFAULTS) ON COMMIT DROP"
        )
        with cur.copy(f"COPY stg ({', '.join(COLS)}) FROM STDIN") as cp:
            for path in files:
                for row, (cd, nm, idx, day) in rows_from(path, warned):
                    cp.write_row(row)
                    m = master.setdefault(cd, {"nm": nm, "idx": idx, "first": day, "last": day})
                    if day >= m["last"]:
                        m.update(nm=nm, idx=idx, last=day)
                    m["first"] = min(m["first"], day)

        cur.execute(
            f"""INSERT INTO fact_etf_daily ({', '.join(COLS)})
                SELECT {', '.join(COLS)} FROM stg
                ON CONFLICT (bas_dd, isu_cd) DO NOTHING"""
        )
        inserted = cur.rowcount

        cur.executemany(
            """INSERT INTO dim_etf (isu_cd, isu_nm, brand, underlying_idx, first_seen, last_seen)
               VALUES (%s, %s, split_part(%s, ' ', 1), %s, %s::date, %s::date)
               ON CONFLICT (isu_cd) DO UPDATE SET
                   isu_nm = EXCLUDED.isu_nm,
                   brand = EXCLUDED.brand,
                   underlying_idx = EXCLUDED.underlying_idx,
                   first_seen = LEAST(dim_etf.first_seen, EXCLUDED.first_seen),
                   last_seen = GREATEST(dim_etf.last_seen, EXCLUDED.last_seen)""",
            [(cd, m["nm"], m["nm"] or "", m["idx"], m["first"], m["last"]) for cd, m in master.items()],
        )
        conn.commit()

    print(f"파일 {len(files)}개, 신규 행 {inserted:,}개, 종목 {len(master):,}개")


if __name__ == "__main__":
    main()
