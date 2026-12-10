"""DB(kodex)를 만들고 sql/ 폴더의 0x_*.sql, 1x_*.sql 파일을 순서대로 적용한다."""
from config import PG, SQL_DIR, connect


def main():
    with connect(dbname="postgres", autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (PG["dbname"],)
        ).fetchone()
        if not exists:
            conn.execute(f'CREATE DATABASE "{PG["dbname"]}"')
            print(f"DB 생성: {PG['dbname']}")

    with connect() as conn:
        for path in sorted(SQL_DIR.glob("*.sql")):
            conn.execute(path.read_text(encoding="utf-8"))
            print(f"적용: {path.name}")
        conn.commit()


if __name__ == "__main__":
    main()
