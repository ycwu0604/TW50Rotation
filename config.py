"""TW50Rotation strategy parameters."""

# Instruments
TICKER_1X = "0050.TW"      # 元大0050 (1x)
TICKER_2X = "00631L.TW"    # 元大每日臺50正2倍 (2x)
TICKER_MACD = "00981A.TW"  # 元大00981A (MACD slope strategy)

# Strategy 1: MA20/100 + Bounce + 2x rotation
MA_SHORT = 20              # Fast MA
MA_EXIT = 100              # Slow MA (regime filter)
EXIT_DAYS = 5              # MA20 < MA100 for N days → CASH
HALF_DAYS = 2              # MA20 < MA100 for N days → 50%
BOUNCE_PCT = 20            # Re-entry: price >= low * 1.20
MOM_WIN = 5                # Momentum window (days)
SWITCH_GAIN_PCT = 35       # 2x→1x: 0050 gain >= 35% from entry

# Backtest start (need >= MA_EXIT bars warmup before this)
BT_START = "2020-06-01"    # First valid day after MA100 warmup

# Strategy 2: MACD slope (00981A)
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
MACD_SLOPE_DAYS = 3        # Exit: slope < 0 for N consecutive days
MACD_RSI_PERIOD = 14
MACD_RSI_ENTRY = 45        # Entry filter: RSI >= 45
MACD_RSI_EXIT = 40         # Exit: RSI < 40
MACD_TIME_STOP = 10        # Exit: held >= 10 days
MACD_START = "2025-01-01"  # Data start for 00981A (enough for warmup)

# Strategy 3: MACD slope SHORT (00981A accent/complement)
SHORT_OSC_MIN = 0.15       # Entry: OSC (histogram) >= 0.15
SHORT_RSI_MIN = 45         # Entry: RSI >= 45
SHORT_RSI_MAX = 75         # Entry: RSI <= 75
SHORT_RSI_EXIT = 80        # Exit: RSI > 80
SHORT_COOLDOWN = 3         # Cooldown days after exit before re-entry
