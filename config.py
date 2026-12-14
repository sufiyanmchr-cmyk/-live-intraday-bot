"""All settings in one place. Change numbers here, not in the logic."""
import os
import datetime as dt

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
T = dt.time

# ---- money ----
CAPITAL = float(os.getenv("CAPITAL", "25000"))
LEVERAGE = float(os.getenv("LEVERAGE", "1"))      # MIS gives more, but 1 is the safe default
RISK_PCT = 0.005                                   # risk 0.5% of capital per trade
RR = 1.5                                           # target = 1.5 x risk

# ---- safety limits ----
MAX_SIGNALS_PER_DAY = 4
MAX_OPEN = 2
DAILY_STOP_R = -2.0          # after the day is down 2R, no new alerts
MAX_COST_R = 0.20            # skip trades where costs would eat more than 0.2R
MAX_FEED_LAG_MIN = 3         # skip new signals if the data is older than this

# ---- strategy: opening range breakout with VWAP and volume ----
OR_START, OR_END = "09:15", "09:29"
OR_MIN_BARS = 12
OR_MIN_PCT, OR_MAX_PCT = 0.004, 0.02
CONFIRM_BARS = 2             # this many consecutive 1-min closes beyond the range
VOL_MULT = 1.5               # recent volume vs the previous 15 bars
MAX_EXT = 0.5                # do not chase: price within 0.5 x range of the breakout level
MIN_RISK_PCT, MAX_RISK_PCT = 0.008, 0.015   # below 0.8% stop distance, costs exceed 0.2R on a small account
NIFTY_BLOCK = 0.003          # no longs if Nifty is down 0.3%+, no shorts if up 0.3%+
LAST_SIGNAL_BAR = T(11, 30)  # no new entries after this bar

# ---- timing ----
LOOP_START = T(9, 25)
EXIT_TIME = T(15, 15)        # square off everything
LOOP_END = T(15, 17)

# ---- costs (Zerodha-style intraday; verify against zerodha.com/charges) ----
SLIPPAGE_PCT = 0.0003        # per side

UNIVERSE = ["RELIANCE", "HDFCBANK", "ICICIBANK", "INFY", "TCS", "SBIN", "AXISBANK", "KOTAKBANK",
            "LT", "ITC", "BHARTIARTL", "HINDUNILVR", "BAJFINANCE", "MARUTI", "SUNPHARMA",
            "TATASTEEL", "NTPC", "POWERGRID", "ONGC", "COALINDIA", "ADANIPORTS", "JSWSTEEL",
            "M&M", "WIPRO", "HCLTECH", "TECHM", "ULTRACEMCO", "TITAN", "ASIANPAINT", "INDUSINDBK"]

CHASE_R = 0.15              # alert says: skip if price already moved this far (in R) past the entry
MAX_CONSEC_ERRORS = 5       # warn me after this many failed data cycles in a row
DATA_DIR = "data"           # daily 1-minute candles are archived here
LOG_FILE = "signals_log.csv"
STATE_FILE = "state.json"
