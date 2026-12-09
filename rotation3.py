"""TW50Rotation: 3-instrument rotation strategy (0050 / 00631L / Cash).

State machine:
  BASE(100% 0050) → HALF(50% 0050): MA20 < MA100 for half_days
  HALF → CASH(0%): MA20 < MA100 for exit_days
  HALF → BASE: MA20 > MA100
  BASE → CASH: MA20 < MA100 for exit_days (direct)
  CASH → LEV(100% 00631L): price >= low * (1+bounce_pct/100) AND mom(mom_win) > 0
  LEV → BASE(100% 0050): 0050 price >= entry_price * (1+switch_gain_pct/100)
  LEV → CASH: MA20 < MA100 for exit_days
"""
from __future__ import annotations
import numpy as np
import pandas as pd

# Import parameters from config
from config import (
    MA_SHORT, MA_EXIT, EXIT_DAYS, HALF_DAYS,
    BOUNCE_PCT, MOM_WIN, SWITCH_GAIN_PCT,
)


def _mom(closes: np.ndarray, i: int, win: int) -> float:
    """Momentum: (close[i] / close[i-win] - 1) * 100"""
    if i < win:
        return 0.0
    return (closes[i] / closes[i - win] - 1) * 100


def _ma(arr: np.ndarray, i: int, window: int) -> float:
    """Simple moving average ending at index i."""
    if i < window - 1:
        return np.nan
    return float(arr[i - window + 1: i + 1].mean())


def run_strategy(closes_1x: np.ndarray, closes_2x: np.ndarray, dates: pd.DatetimeIndex) -> dict:
    """Run the 3-instrument rotation strategy.

    Args:
        closes_1x: Array of 0050 daily closes.
        closes_2x: Array of 00631L daily closes.
        dates: Datetime index aligned with closes.

    Returns:
        dict with keys:
          - positions: list of (date, position_float, label) for each day
          - trades: list of (date, from_label, to_label)
          - current: (position_float, label) — the last day's position
    """
    n = len(closes_1x)
    positions = []  # (date, pos, label)
    trades = []     # (date, from, to)

    # State dict (matches old sig_3inst structure exactly)
    st = {
        'state': 'BASE',   # BASE, HALF, OFF, LEV
        'streak': 0,
        'low_since_exit': None,
        'entry_price': None,
    }
    prev_label = "100% 0050"

    for i in range(n):
        c = closes_1x[i]

        # Warmup: return BASE (1x) like old code
        if i < MA_EXIT:
            positions.append((dates[i], 1.0, "WARMUP"))
            continue

        ma20 = _ma(closes_1x, i, MA_SHORT)
        ma100 = _ma(closes_1x, i, MA_EXIT)
        if np.isnan(ma20) or np.isnan(ma100) or ma100 == 0:
            positions.append((dates[i], 1.0, "WARMUP"))
            continue

        below = ma20 < ma100

        # --- State machine (exact match to old sig_3inst) ---
        if st['state'] == 'BASE':
            if below:
                st['streak'] += 1
            else:
                st['streak'] = 0
            if st['streak'] >= EXIT_DAYS:
                st['state'] = 'OFF'
                st['low_since_exit'] = c
            elif st['streak'] >= HALF_DAYS:
                st['state'] = 'HALF'

        elif st['state'] == 'HALF':
            if below:
                st['streak'] += 1
                if st['streak'] >= EXIT_DAYS:
                    st['state'] = 'OFF'
                    st['low_since_exit'] = c
            else:
                st['streak'] = 0
                st['state'] = 'BASE'

        elif st['state'] == 'OFF':
            # Track low
            if st['low_since_exit'] is None or c < st['low_since_exit']:
                st['low_since_exit'] = c
            # Re-entry: bounce + momentum
            bounce_needed = st['low_since_exit'] * (1 + BOUNCE_PCT / 100)
            mom = _mom(closes_1x, i, MOM_WIN)
            if c >= bounce_needed and not np.isnan(mom) and mom > 0:
                st['state'] = 'LEV'
                st['entry_price'] = c  # 0050 price at entry
                st['low_since_exit'] = None
                st['streak'] = 0

        elif st['state'] == 'LEV':
            # Check switch to 1x (based on 0050 gain)
            price_gain = (c / st['entry_price'] - 1) * 100 if st['entry_price'] else 0
            if price_gain >= SWITCH_GAIN_PCT:
                st['state'] = 'BASE'
                st['entry_price'] = None
            else:
                # Still in LEV, check hard exit
                if below:
                    st['streak'] += 1
                else:
                    st['streak'] = 0
                if st['streak'] >= EXIT_DAYS:
                    st['state'] = 'OFF'
                    st['low_since_exit'] = c
                    st['entry_price'] = None

        # --- Position output ---
        if st['state'] == 'BASE':
            pos, label = 1.0, "100% 0050"
        elif st['state'] == 'HALF':
            pos, label = 0.5, "50% 0050"
        elif st['state'] == 'OFF':
            pos, label = 0.0, "Cash (or Bond)"
        elif st['state'] == 'LEV':
            pos, label = 2.0, "100% 00631L (2x)"

        # Record trade
        if label != prev_label:
            trades.append((dates[i], prev_label, label))
            prev_label = label

        positions.append((dates[i], pos, label))

    return {
        "positions": positions,
        "trades": trades,
        "current": positions[-1] if positions else (None, 0.0, "UNKNOWN"),
    }


def compute_returns(positions: list, closes_1x: np.ndarray, closes_2x: np.ndarray) -> pd.DataFrame:
    """Compute daily portfolio returns given positions.

    Returns DataFrame with columns: date, strat_ret, bh_ret, cum_strat, cum_bh
    """
    rows = []
    for i in range(1, len(positions)):
        date = positions[i][0]
        pos = positions[i - 1][1]  # allocation decided at previous close

        if pos == 0.0:
            day_ret = 0.0
        elif pos == 2.0:
            day_ret = closes_2x[i] / closes_2x[i - 1] - 1
        elif pos == 1.0:
            day_ret = closes_1x[i] / closes_1x[i - 1] - 1
        elif pos == 0.5:
            day_ret = 0.5 * (closes_1x[i] / closes_1x[i - 1] - 1)

        bh_ret = closes_1x[i] / closes_1x[i - 1] - 1
        rows.append((date, day_ret, bh_ret))

    df = pd.DataFrame(rows, columns=["date", "strat_ret", "bh_ret"])
    df["cum_strat"] = (1 + df["strat_ret"]).cumprod() - 1
    df["cum_bh"] = (1 + df["bh_ret"]).cumprod() - 1
    return df


def compute_metrics(df: pd.DataFrame) -> dict:
    """Compute performance metrics from a returns DataFrame.
    
    Recomputes cumulative from the slice's daily returns (not the full-period cum).
    """
    if df.empty:
        return {"total_ret": 0, "total_bh": 0, "excess": 0, "mdd": 0, "days": 0}

    # Recompute cumulative from daily returns within this slice
    cum_strat = (1 + df["strat_ret"]).cumprod() - 1
    cum_bh = (1 + df["bh_ret"]).cumprod() - 1

    total_ret = cum_strat.iloc[-1] * 100
    total_bh = cum_bh.iloc[-1] * 100

    # MDD (on strategy)
    eq = 1 + cum_strat
    peak = eq.cummax()
    dd = eq / peak - 1
    mdd = dd.min() * 100

    return {
        "total_ret": total_ret,
        "total_bh": total_bh,
        "excess": total_ret - total_bh,
        "mdd": mdd,
        "days": len(df),
    }
