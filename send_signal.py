"""
TW50Rotation Signal Sender (combined: 0050 rotation + 00981A MACD slope)
==========================================================================
Compares current positions for BOTH strategies with the last recorded state.
If either changed → sends a combined position-change alert.
If neither changed → sends a combined daily summary.

State is persisted in data/last_signal.json (committed to repo via CI).

Usage:
    python send_signal.py

Environment variables:
    LINE_CHANNEL_ACCESS_TOKEN
    LINE_USER_ID (optional: LINE_USER_ID_2)
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from rotation3 import run_strategy
from macd_slope import run_macd_slope, run_macd_short
from notify_line import send_combined_alert, send_combined_summary

DATA_FILE = Path(__file__).parent / "data" / "aligned.json"
MACD_DATA_FILE = Path(__file__).parent / "data" / "00981A.json"
STATE_FILE = Path(__file__).parent / "data" / "last_signal.json"


def main():
    # === Load 0050 data ===
    if not DATA_FILE.exists():
        print(f"[FATAL] Data not found: {DATA_FILE}", file=sys.stderr)
        sys.exit(1)

    data = json.load(open(DATA_FILE, encoding="utf-8"))
    dates = data["dates"]
    closes_1x = np.array(data["closes_1x"], dtype=np.float64)
    closes_2x = np.array(data["closes_2x"], dtype=np.float64)

    # Run 0050 strategy
    dates_pd = pd.DatetimeIndex(dates)
    result = run_strategy(closes_1x, closes_2x, dates_pd)
    trades = result["trades"]
    last_date, current_pos, current_label = result["current"]
    last_date = str(last_date)
    if current_pos == 0.0:
        current_label = "Cash (or Bond) 100%"
    price_1x = float(closes_1x[-1])
    price_2x = float(closes_2x[-1])

    # === Load 00981A data ===
    macd_label = "N/A"
    price_981a = 0.0
    macd_trades = []
    short_label = "FLAT"
    short_pos = 0.0
    try:
        macd_data = json.load(open(MACD_DATA_FILE, encoding="utf-8"))
        macd_dates = pd.DatetimeIndex(macd_data["dates"])
        macd_closes = np.array(macd_data["closes"], dtype=np.float64)

        macd_result = run_macd_slope(macd_closes, macd_dates)
        macd_cur_date, macd_cur_pos, macd_label = macd_result["current"]
        macd_trades = macd_result["trades"]
        price_981a = float(macd_closes[-1])
        if macd_cur_pos == 0.0:
            macd_label = "Cash (or Bond) 100%"

        # Short strategy
        macd_short_result = run_macd_short(macd_closes, macd_dates)
        _, short_pos, short_label = macd_short_result["current"]
    except Exception as e:
        print(f"[WARN] 00981A data unavailable: {e}")
        macd_label = "N/A"

    # === Load previous state ===
    prev_state = None
    if STATE_FILE.exists():
        prev_state = json.load(open(STATE_FILE, encoding="utf-8"))
        print(f"[Signal] Previous: {prev_state.get('date')} → 0050:{prev_state.get('label')} "
              f"00981A:{prev_state.get('macd_label')} Short:{prev_state.get('short_label', 'FLAT')}")

    # Determine if anything changed
    prev_0050_label = prev_state.get("label", "N/A") if prev_state else "N/A (first run)"
    prev_macd_label = prev_state.get("macd_label", "N/A") if prev_state else "N/A (first run)"
    prev_short_label = prev_state.get("short_label", "FLAT") if prev_state else "FLAT (first run)"
    prev_short_pos = prev_state.get("short_pos", 0.0) if prev_state else 0.0

    pos_changed = (prev_state is None or
                   prev_state.get("pos") != current_pos or
                   prev_state.get("macd_pos") != macd_cur_pos or
                   prev_state.get("short_pos") != short_pos)

    # Build reason
    reason = ""
    reasons = []
    if prev_state is None or prev_state.get("pos") != current_pos:
        if trades:
            last_trade_date, last_from, last_to = trades[-1]
            reasons.append(f"0050: {last_trade_date}: {last_from} → {last_to}")
    if prev_state is None or prev_state.get("macd_pos") != macd_cur_pos:
        if macd_trades:
            t = macd_trades[-1]
            reasons.append(f"00981A: {t['entry_date'].strftime('%m-%d')} entry → {t['reason']} exit")
    if prev_state is None or prev_state.get("short_pos") != short_pos:
        if short_pos == -1.0:
            reasons.append(f"Short: ENTRY @{price_981a:.2f}")
        else:
            reasons.append(f"Short: EXIT (slope/RSI)")
    reason = " | ".join(reasons)

    # Send notification
    if pos_changed:
        ok = send_combined_alert(
            prev_0050_label, current_label,
            prev_macd_label, macd_label,
            prev_short_label, short_label,
            price_1x, price_2x, price_981a,
            last_date, reason
        )
    else:
        ok = send_combined_summary(
            current_label, macd_label, short_label,
            price_1x, price_2x, price_981a,
            last_date
        )

    # Update state file
    new_state = {
        "date": last_date,
        "pos": float(current_pos),
        "label": current_label,
        "price_1x": price_1x,
        "price_2x": price_2x,
        "macd_pos": float(macd_cur_pos) if macd_cur_pos is not None else 0.0,
        "macd_label": macd_label,
        "short_pos": float(short_pos),
        "short_label": short_label,
        "price_981a": price_981a,
    }
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(new_state, f, indent=2, ensure_ascii=False)
    print(f"[Signal] State saved: {last_date} → 0050:{current_label} 00981A:{macd_label} Short:{short_label}")

    if not ok:
        print("[Signal] LINE notification FAILED (no token or send error)")


if __name__ == "__main__":
    main()
