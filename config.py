"""
Central configuration for the trading engine.

Everything tunable lives here so the logic stays clean and a backtest can
sweep these values without touching the engine code.
"""

# ---------------------------------------------------------------------------
# Instruments — exactly the set you asked for. Nothing more.
# 14 FX pairs + Gold, Silver, Bitcoin, Oil.
# ---------------------------------------------------------------------------
FX_PAIRS = [
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF",
    "AUDUSD", "USDCAD", "NZDUSD", "EURJPY",
    "GBPJPY", "EURGBP", "AUDJPY", "EURAUD",
    "GBPCHF", "CADJPY",
]
COMMODITIES_AND_CRYPTO = ["XAUUSD", "XAGUSD", "WTIUSD", "BTCUSD"]
INSTRUMENTS = FX_PAIRS + COMMODITIES_AND_CRYPTO

# Instruments where REAL traded volume exists (centralized: crypto + the
# futures proxies you'd pull from CME). Spot FX only has a tick-count proxy,
# so volume-based zones there are weaker and flagged as such downstream.
REAL_VOLUME_INSTRUMENTS = {"BTCUSD", "XAUUSD", "XAGUSD", "WTIUSD"}

# ---------------------------------------------------------------------------
# Confluence weights — macro is the driver, technicals are timing/agreement.
# These two must sum to 1.0.
# ---------------------------------------------------------------------------
WEIGHT_MACRO = 0.60      # fundamentals set direction
WEIGHT_TECHNICAL = 0.40  # technicals confirm timing + agreement

# Within the macro score, sub-weights (must sum to 1.0)
MACRO_SUBWEIGHTS = {
    "rate_path_differential": 0.45,   # expected policy path, not just current rate
    "data_surprise": 0.30,            # actual vs consensus (NFP, CPI, GDP, unemployment)
    "growth_inflation_trend": 0.25,   # slower-moving backdrop
}

# Within the technical score, sub-weights (must sum to 1.0)
TECH_SUBWEIGHTS = {
    "trend": 0.55,        # multi-EMA trend alignment + slope (primary)
    "momentum": 0.25,     # rate of change
    "volume_location": 0.20,  # price vs Point of Control / value area
}

# ---------------------------------------------------------------------------
# Decision thresholds (on the final signed score, range roughly -100..+100)
# ---------------------------------------------------------------------------
WAIT_BAND = 30.0     # |score| below this => WAIT (no conviction)
STRONG_BAND = 60.0   # |score| above this => strong conviction tag

# Hard rule: technicals must AGREE with macro direction to fire a trade.
# If they conflict, the engine WAITs regardless of score magnitude.
REQUIRE_TREND_AGREEMENT = True

# ---------------------------------------------------------------------------
# Risk model (quantitative SL/TP — no "yesterday's high" nonsense)
# ---------------------------------------------------------------------------
ATR_PERIOD = 14
SL_ATR_MULT = 1.5         # stop = entry -/+ 1.5 * ATR
TP_RR_TARGETS = [2.0, 3.0]  # TP1 at 2R, TP2 at 3R
SNAP_TP_TO_VOLUME_NODE = True  # if a structural volume node sits near an RR target, use it

# ---------------------------------------------------------------------------
# Automation — OFF by default. Proving the system precedes flipping this on.
# When you're ready it's genuinely "a matter of clicks": set True + add creds.
# ---------------------------------------------------------------------------
AUTOMATION_ENABLED = False
MAX_RISK_PER_TRADE_PCT = 0.5   # % of equity risked per trade (hard cap)
MAX_DAILY_LOSS_PCT = 2.0       # kill-switch: stop trading for the day past this
