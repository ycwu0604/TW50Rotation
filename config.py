"""TW50Rotation strategy parameters."""

# Instruments
TICKER_1X = "0050.TW"      # 元大0050 (1x)
TICKER_2X = "00631L.TW"    # 元大每日臺50正2倍 (2x)

# Strategy parameters
MA_SHORT = 20              # Fast MA
MA_EXIT = 100              # Slow MA (regime filter)
EXIT_DAYS = 5              # MA20 < MA100 for N days → CASH
HALF_DAYS = 2              # MA20 < MA100 for N days → 50%
BOUNCE_PCT = 20            # Re-entry: price >= low * 1.20
MOM_WIN = 5                # Momentum window (days)
SWITCH_GAIN_PCT = 35       # 2x→1x: 0050 gain >= 35% from entry

# Backtest start (need >= MA_EXIT bars warmup before this)
BT_START = "2020-06-01"    # First valid day after MA100 warmup
