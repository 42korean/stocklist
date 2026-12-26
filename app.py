"""하루 1회 실행되어 Supabase stocks_master 테이블을 갱신한다."""

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from pykrx import stock

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")
TABLE = "stocks_master"


def collect_rows():
    today = stock.get_nearest_business_day_in_a_week()
    rows = {}
    markets = [
        ("KOSPI", stock.get_market_ticker_list(today, market="KOSPI")),
        ("KOSDAQ", stock.get_market_ticker_list(today, market="KOSDAQ")),
        ("ETF", stock.get_etf_ticker_list(today)),
    ]
    close_prices = {}
    try:
        ohlcv = stock.get_market_ohlcv_by_ticker(today, market="ALL")
        for ticker, value in ohlcv["종가"].items():
            # 중복 종목코드가 있으면 DataFrame이 될 수 있어 첫 값만 사용
            if hasattr(value, "iloc"):
                value = value.iloc[0]
            close_prices[ticker] = float(value)
    except Exception as error:
        print(f"종가 조회 실패, 가격 없이 진행합니다: {error}")

    for stock_type, tickers in markets:
        for ticker in tickers:
            rows[ticker] = {
                "stock_code": ticker,
                "stock_name": stock.get_market_ticker_name(ticker) or ticker,
                "stock_type": stock_type,
                "prev_close_price": close_prices.get(ticker),
                "prev_close_date": f"{today[:4]}-{today[4:6]}-{today[6:]}",
                "price_updated_at": datetime.now(timezone(timedelta(hours=9))).isoformat(),
            }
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
