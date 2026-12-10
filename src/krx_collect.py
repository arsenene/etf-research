"""KRX OPEN API ETF 일별매매정보 수집.

날짜 하나를 호출하면 그날의 전체 ETF가 내려온다. 날짜별 JSON으로 저장하므로
중간에 끊겨도 다시 실행하면 받은 날짜는 건너뛴다.

  python src/krx_collect.py --test 20261127
  python src/krx_collect.py --start 20220101 --end 20261130
"""
import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import KRX_API_DIR, KRX_API_KEY, require  # noqa: E402

URL = "https://data-dbg.krx.co.kr/svc/apis/etp/etf_bydd_trd"


def fetch(day: str) -> dict:
    resp = requests.get(
        URL,
        headers={"AUTH_KEY": require(KRX_API_KEY, "KRX_API_KEY")},
        params={"basDd": day},
        timeout=30,
    )
    if resp.status_code in (401, 403):
        raise SystemExit(
            f"[KRX {resp.status_code}] 인증 실패. 인증키와 'ETF 일별매매정보' API 이용신청 승인 여부를 확인하세요.\n{resp.text[:300]}"
        )
    resp.raise_for_status()
    return resp.json()


def weekdays(start: str, end: str):
    d = dt.datetime.strptime(start, "%Y%m%d").date()
    last = dt.datetime.strptime(end, "%Y%m%d").date()
    while d <= last:
        if d.weekday() < 5:
            yield d.strftime("%Y%m%d")
        d += dt.timedelta(days=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", metavar="YYYYMMDD", help="하루만 호출해서 응답 구조 출력")
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--sleep", type=float, default=0.3)
    args = ap.parse_args()

    if args.test:
        data = fetch(args.test)
        rows = data.get("OutBlock_1", [])
        print(f"응답 키: {list(data.keys())}, 종목 수: {len(rows)}")
        if rows:
            print(json.dumps(rows[0], ensure_ascii=False, indent=2))
        return

    if not (args.start and args.end):
        ap.error("--start 와 --end 를 지정하세요 (또는 --test)")

    KRX_API_DIR.mkdir(parents=True, exist_ok=True)
    days = list(weekdays(args.start, args.end))
    done = skipped = 0
    for i, day in enumerate(days, 1):
        path = KRX_API_DIR / f"{day}.json"
        if path.exists():
            skipped += 1
            continue
        data = fetch(day)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        done += 1
        if i % 50 == 0:
            print(f"{i}/{len(days)} ({day})")
        time.sleep(args.sleep)
    print(f"완료: 신규 {done}일, 기존 {skipped}일 (휴장일은 빈 파일로 저장됨)")


if __name__ == "__main__":
    main()
