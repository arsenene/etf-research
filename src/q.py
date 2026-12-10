"""SQL 한 줄 조회 도우미:  python src/q.py "SELECT ..."   또는   python src/q.py -f 파일.sql"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import connect  # noqa: E402

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 500)
pd.set_option("display.max_columns", 50)


def query(sql: str) -> pd.DataFrame:
    with connect() as conn:
        cur = conn.execute(sql)
        return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])


if __name__ == "__main__":
    sql = Path(sys.argv[2]).read_text(encoding="utf-8") if sys.argv[1] == "-f" else sys.argv[1]
    print(query(sql).to_string(index=False))
