"""MACD Slope strategy for 00981A (short-term 1-2 week rotation with Cash).

Entry: MACD histogram slope crosses from negative to positive AND RSI >= MACD_RSI_ENTRY
Exit:  slope < 0 for MACD_SLOPE_DAYS consecutive days,
       OR RSI < MACD_RSI_EXIT,
       OR held >= MACD_TIME_STOP days (whichever first)
Position: 100% 00981A or Cash (0%)
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from config import (
    MACD_FAST, MACD_SLOW, MACD_SIGNAL,
    MACD_SLOPE_DAYS, MACD_RSI_PERIOD,
    MACD_RSI_ENTRY, MACD_RSI_EXIT, MACD_TIME_STOP,
    SHORT_OSC_MIN, SHORT_RSI_MIN, SHORT_RSI_MAX,
    SHORT_RSI_EXIT, SHORT_COOLDOWN,
)


def ema(arr: np.ndarray, span: int) -> np.ndarray:
    out = np.zeros(len(arr))
    out[0] = arr[0]
    a = 2.0 / (span + 1)
    for i in range(1, len(arr)):
        out[i] = arr[i] * a + out[i - 1] * (1 - a)
    return out


def compute_rsi(closes: np.ndarray, period: int = 14) -> np.ndarray:
    out = np.zeros(len(closes))
    if len(closes) <= period:
        return out
    gains = np.diff(closes)
    up = np.where(gains > 0, gains, 0.0)
    dn = np.where(gains < 0, -gains, 0.0)
    au = up[:period].mean()
    ad = dn[:period].mean()
    out[period] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
    for i in range(period + 1, len(closes)):
        au = (au * (period - 1) + up[i - 1]) / period
        ad = (ad * (period - 1) + dn[i - 1]) / period
        out[i] = 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)
    return out


def compute_macd_hist(closes: np.ndarray) -> np.ndarray:
    macd_line = ema(closes, MACD_FAST) - ema(closes, MACD_SLOW)
    signal_line = ema(macd_line, MACD_SIGNAL)
    return macd_line - signal_line


def run_macd_slope(closes: np.ndarray, dates: pd.DatetimeIndex) -> dict:
    """Run the MACD slope strategy on 00981A.

    Args:
        closes: Array of 00981A daily closes.
        dates: Datetime index aligned with closes.

    Returns:
        dict with keys:
          - positions: list of (date, pos_float, label) for each day
          - trades: list of (date, from_label, to_label, ret_pct, reason, days)
          - current: (date, pos_float, label) — the last day's position
          - indicators: dict with rsi, hist, slope arrays (for display)
    """
    n = len(closes)
    WARMUP = 40  # Enough for MACD(12,26,9) + RSI(14)

    rsi_arr = compute_rsi(closes, MACD_RSI_PERIOD)
    hist_arr = compute_macd_hist(closes)
    slope_arr = np.diff(hist_arr, prepend=hist_arr[0])

    positions = []
    trades = []
    holding = False
    entry_i = 0
    entry_price = 0.0
    prev_label = "Cash"

    for i in range(WARMUP, n):
        if not holding:
            # Entry: slope crosses from negative to positive AND RSI >= threshold
            if i > 0 and slope_arr[i - 1] < 0 and slope_arr[i] >= 0:
                if rsi_arr[i] >= MACD_RSI_ENTRY:
                    holding = True
                    entry_i = i
                    entry_price = closes[i]
                    label = "100% 00981A"
                else:
                    label = "Cash"
            else:
                label = "Cash"
        else:
            # Exit checks
            do_exit = False
            exit_reason = None

            # Check 1: slope < 0 for N consecutive days
            if all(slope_arr[i - k] < 0 for k in range(MACD_SLOPE_DAYS)):
                do_exit = True
                exit_reason = "slope"
            # Check 2: RSI < exit threshold
            elif rsi_arr[i] < MACD_RSI_EXIT:
                do_exit = True
                exit_reason = "RSI"
            # Check 3: time stop
            elif (i - entry_i) >= MACD_TIME_STOP:
                do_exit = True
                exit_reason = f"{MACD_TIME_STOP}d"

            if do_exit:
                ret_pct = (closes[i] / entry_price - 1) * 100
                trades.append({
                    "entry_date": dates[entry_i],
                    "exit_date": dates[i],
                    "from_label": "100% 00981A",
                    "to_label": "Cash",
                    "ret_pct": ret_pct,
                    "reason": exit_reason,
                    "days": i - entry_i,
                    "rsi_entry": rsi_arr[entry_i],
                    "hist_entry": hist_arr[entry_i],
                })
                holding = False
                label = "Cash"
                prev_label = "100% 00981A"
            else:
                label = "100% 00981A"
                prev_label = "100% 00981A"

        positions.append((dates[i], 1.0 if label == "100% 00981A" else 0.0, label))

    # If still holding at end, record open trade
    if holding:
        ret_pct = (closes[-1] / entry_price - 1) * 100
        trades.append({
            "entry_date": dates[entry_i],
            "exit_date": dates[-1],
            "from_label": "100% 00981A",
            "to_label": "Cash (pending)",
            "ret_pct": ret_pct,
            "reason": "OPEN",
            "days": n - 1 - entry_i,
            "rsi_entry": rsi_arr[entry_i],
            "hist_entry": hist_arr[entry_i],
        })

    current = positions[-1] if positions else (dates[0], 0.0, "Cash")

    return {
        "positions": positions,
        "trades": trades,
        "current": current,
        "indicators": {
            "rsi": rsi_arr,
            "hist": hist_arr,
            "slope": slope_arr,
        },
    }


def run_macd_short(closes: np.ndarray, dates: pd.DatetimeIndex) -> dict:
    """Run the MACD slope SHORT strategy on 00981A.

    Entry:  slope crosses +→- AND OSC >= SHORT_OSC_MIN AND RSI in [SHORT_RSI_MIN, SHORT_RSI_MAX]
    Exit:   slope >= 0 OR RSI > SHORT_RSI_EXIT
    Cooldown: SHORT_COOLDOWN days after exit.

    Returns:
        dict with keys:
          - positions: list of (date, pos_float, label) — pos: -1.0 short, 0.0 flat
          - trades: list of dicts (same format as long, with side="short")
          - current: (date, pos_float, label)
          - indicators: dict with rsi, hist, slope arrays
    """
    n = len(closes)
    WARMUP = 40

    rsi_arr = compute_rsi(closes, MACD_RSI_PERIOD)
    hist_arr = compute_macd_hist(closes)
    slope_arr = np.diff(hist_arr, prepend=hist_arr[0])

    positions = []
    trades = []
    in_short = False
    entry_i = 0
    entry_price = 0.0
    cooldown_until = -1  # index until which re-entry is blocked

    for i in range(WARMUP, n):
        if not in_short:
            if i <= cooldown_until:
                label = "FLAT"
            else:
                # Entry: slope crosses +→- AND OSC >= min AND RSI in range
                if (i > 0 and slope_arr[i - 1] >= 0 and slope_arr[i] < 0
                        and hist_arr[i] >= SHORT_OSC_MIN
                        and SHORT_RSI_MIN <= rsi_arr[i] <= SHORT_RSI_MAX):
                    in_short = True
                    entry_i = i
                    entry_price = closes[i]
                    label = "SHORT"
                else:
                    label = "FLAT"
        else:
            # Exit checks
            do_exit = False
            exit_reason = None

            if slope_arr[i] >= 0:
                do_exit = True
                exit_reason = "slope"
            elif rsi_arr[i] > SHORT_RSI_EXIT:
                do_exit = True
                exit_reason = "RSI"

            if do_exit:
                # Short P&L: profit when price drops
                ret_pct = (entry_price / closes[i] - 1) * 100
                trades.append({
                    "entry_date": dates[entry_i],
                    "exit_date": dates[i],
                    "from_label": "SHORT",
                    "to_label": "FLAT",
                    "ret_pct": ret_pct,
                    "reason": exit_reason,
                    "days": i - entry_i,
                    "rsi_entry": rsi_arr[entry_i],
                    "hist_entry": hist_arr[entry_i],
                })
                in_short = False
                cooldown_until = i + SHORT_COOLDOWN
                label = "FLAT"
            else:
                label = "SHORT"

        positions.append((dates[i], -1.0 if label == "SHORT" else 0.0, label))

    # Open short at end
    if in_short:
        ret_pct = (entry_price / closes[-1] - 1) * 100
        trades.append({
            "entry_date": dates[entry_i],
            "exit_date": dates[-1],
            "from_label": "SHORT",
            "to_label": "FLAT (pending)",
            "ret_pct": ret_pct,
            "reason": "OPEN",
            "days": n - 1 - entry_i,
            "rsi_entry": rsi_arr[entry_i],
            "hist_entry": hist_arr[entry_i],
        })

    current = positions[-1] if positions else (dates[0], 0.0, "FLAT")

    return {
        "positions": positions,
        "trades": trades,
        "current": current,
        "indicators": {
            "rsi": rsi_arr,
            "hist": hist_arr,
            "slope": slope_arr,
        },
    }
