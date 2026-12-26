"""하루 1회 실행되어 Supabase stocks_master 테이블을 갱신한다.

KRX 로그인 없이 네이버 금융 공개 API로 종목 목록과 종가를 조회한다.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")
TABLE = "stocks_master"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def fetch_json(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def collect_rows():
    now = datetime.now(timezone(timedelta(hours=9))).isoformat()
    rows = {}

    # 코스피·코스닥 (ETF/ETN 포함)
    for market in ("KOSPI", "KOSDAQ"):
        page = 1
        while True:
            data = fetch_json(
                f"https://m.stock.naver.com/api/stocks/marketValue/{market}"
                f"?page={page}&pageSize=100"
            )
            stocks = data.get("stocks") or []
            if not stocks:
                break
            for item in stocks:
                code = item["itemCode"]
                end_type = (item.get("stockEndType") or "stock").upper()
                stock_type = end_type if end_type in ("ETF", "ETN") else market
                close = item.get("closePriceRaw")
                rows[code] = {
                    "stock_code": code,
                    "stock_name": item["stockName"],
                    "stock_type": stock_type,
                    "prev_close_price": float(close) if close else None,
                    "prev_close_date": (item.get("localTradedAt") or "")[:10] or None,
                    "price_updated_at": now,
                }
            if page * 100 >= int(data.get("totalCount") or 0):
                break
            page += 1

    return list(rows.values())


def upsert(rows):
    url = f"{SUPABASE_URL}/rest/v1/{TABLE}?on_conflict=stock_code"
    for start in range(0, len(rows), 500):
        chunk = rows[start:start + 500]
        request = urllib.request.Request(
            url,
            data=json.dumps(chunk).encode("utf-8"),
            headers={
                "apikey": SUPABASE_KEY,
                "Authorization": f"Bearer {SUPABASE_KEY}",
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                print(f"{start + len(chunk)}/{len(rows)} upsert 완료 (HTTP {response.status})")
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", errors="replace")[:500]
            print(f"Supabase upsert 실패: HTTP {error.code} {body}", file=sys.stderr)
            raise SystemExit(1)


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        print("SUPABASE_URL 또는 SUPABASE_KEY가 없습니다.", file=sys.stderr)
        raise SystemExit(2)
    rows = collect_rows()
    print(f"수집 종목 수: {len(rows)}")
    upsert(rows)
    print("완료")


if __name__ == "__main__":
    main()
