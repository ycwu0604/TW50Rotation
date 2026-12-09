"""
TW50Rotation Signal Sender
===========================
Compares current strategy position with the last recorded position.
If changed → sends a position-change alert (special rendering).
If same → sends a daily summary.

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
from notify_line import send_position_alert, send_daily_summary

DATA_FILE = Path(__file__).parent / "data" / "aligned.json"
STATE_FILE = Path(__file__).parent / "data" / "last_signal.json"


def main():
    # Load data
    if not DATA_FILE.exists():
        print(f"[FATAL] Data not found: {DATA_FILE}", file=sys.stderr)
        sys.exit(1)

    data = json.load(open(DATA_FILE, encoding="utf-8"))
    dates = data["dates"]
    closes_1x = np.array(data["closes_1x"], dtype=np.float64)
    closes_2x = np.array(data["closes_2x"], dtype=np.float64)

    # Run strategy
    dates_pd = pd.DatetimeIndex(dates)
    result = run_strategy(closes_1x, closes_2x, dates_pd)
    trades = result["trades"]  # list of (date_str, prev_label, new_label)

    # Current state: result["current"] = (date_str, pos_float, label_str)
    last_date, current_pos, current_label = result["current"]
    last_date = str(last_date)  # ensure string (may be Timestamp)
    # Add percentage to Cash label for consistency
    if current_pos == 0.0:
        current_label = "Cash (or Bond) 100%"
    price_1x = float(closes_1x[-1])
    price_2x = float(closes_2x[-1])

    # Load previous state
    prev_state = None
    if STATE_FILE.exists():
        prev_state = json.load(open(STATE_FILE, encoding="utf-8"))
        print(f"[Signal] Previous: {prev_state.get('date')} → {prev_state.get('label')}")

    # Build reason from most recent trade
    reason = ""
    if trades:
        last_trade_date, last_from, last_to = trades[-1]
        reason = f"{last_trade_date}: {last_from} → {last_to}"

    # Send notification
    if prev_state is None or prev_state.get("pos") != current_pos:
        # Position changed (or first run)
        prev_label = prev_state.get("label", "N/A") if prev_state else "N/A (first run)"
        ok = send_position_alert(prev_label, current_label, price_1x, price_2x, last_date, reason)
    else:
        # No change — daily summary
        ok = send_daily_summary(current_label, price_1x, price_2x, last_date)

    # Update state file
    new_state = {
        "date": last_date,
        "pos": float(current_pos),
        "label": current_label,
        "price_1x": price_1x,
        "price_2x": price_2x,
    }
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(new_state, f, indent=2, ensure_ascii=False)
    print(f"[Signal] State saved: {last_date} → {current_label}")

    if not ok:
        print("[Signal] LINE notification FAILED (no token or send error)")


if __name__ == "__main__":
    main()
