"""Fetch daily close data from Yahoo Finance for 0050.TW and 00631L.TW."""
from __future__ import annotations
import json
import subprocess
import sys
import os
from pathlib import Path

import requests
import pandas as pd

TICKERS = ["0050.TW", "00631L.TW"]
START_DATE = "2020-01-01"
OUT_DIR = Path(__file__).parent / "data"


def fetch_yahoo(ticker: str, start: str, end: str | None = None) -> pd.DataFrame:
    """Fetch daily OHLCV from Yahoo Finance API."""
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
        f"?period1=0&period2=0&interval=1d"
        f"&events=history"
    )
    # Use period1/period2 for date range
    from datetime import datetime, timezone
    p1 = int(datetime.strptime(start, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
    p2 = int(datetime.now(timezone.utc).timestamp()) if end is None else int(
        datetime.strptime(end, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
    )
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
        f"?period1={p1}&period2={p2}&interval=1d"
    )
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        r = requests.get(url, headers=headers, timeout=30)
    except requests.exceptions.SSLError:
        import urllib3
        urllib3.disable_warnings()
        r = requests.get(url, headers=headers, timeout=30, verify=False)
    r.raise_for_status()
    data = r.json()["chart"]["result"][0]
    ts = data["timestamp"]
    closes = data["indicators"]["quote"][0]["close"]

    dates = pd.to_datetime(ts, unit="s").normalize()
    df = pd.DataFrame({"date": dates, "close": closes}).dropna()
    df = df.set_index("date")
    return df


def main():
    OUT_DIR.mkdir(exist_ok=True)
    all_data = {}

    for ticker in TICKERS:
        print(f"Fetching {ticker}...")
        try:
            df = fetch_yahoo(ticker, START_DATE)
            print(f"  {len(df)} bars: {df.index[0].date()} -> {df.index[-1].date()}")
            all_data[ticker] = df
        except Exception as e:
            print(f"  ERROR: {e}")
            sys.exit(1)

    # Align on common dates
    common_idx = all_data[TICKERS[0]].index
    for t in TICKERS[1:]:
        common_idx = common_idx.intersection(all_data[t].index)

    print(f"\nCommon bars: {len(common_idx)} ({common_idx[0].date()} -> {common_idx[-1].date()})")

    # Save aligned data
    out = {
        "dates": [d.strftime("%Y-%m-%d") for d in common_idx],
        "closes_1x": [float(all_data[TICKERS[0]].loc[d, "close"]) for d in common_idx],
        "closes_2x": [float(all_data[TICKERS[1]].loc[d, "close"]) for d in common_idx],
    }
    out_file = OUT_DIR / "aligned.json"
    with open(out_file, "w") as f:
        json.dump(out, f)
    print(f"Saved -> {out_file}")


if __name__ == "__main__":
    main()
