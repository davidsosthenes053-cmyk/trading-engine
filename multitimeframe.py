"""
multitimeframe.py — higher-timeframe trend filter ("multi-timeframe" = looking at
more than one chart size at once).

Idea in one line:
    Only allow a trade in the direction the BIG chart is already going.
    The 1-hour chart times the entry; the daily chart decides which way you're
    even ALLOWED to trade. Stops you buying into a daily downtrend (fighting the
    main current) or selling into a daily uptrend.

How it judges the big-chart direction:
    Pulls daily candles and compares two moving averages — a faster one (~20 days)
    and a slower one (~50 days). A "moving average" = the average price over the
    last N days, which smooths out noise.
        faster average ABOVE slower -> price rising  -> trend UP
        faster average BELOW slower -> price falling -> trend DOWN
        the two almost touching      -> no clear trend -> FLAT (skip)

Use (one call):
    from multitimeframe import trend_gate
    allowed, htf = trend_gate(provider, "XAUUSD", "BUY")
    if not allowed:
        decision = "WAIT"
"""

from __future__ import annotations
from dataclasses import dataclass
import pandas as pd

# ---- settings you can tune ----
HTF_TIMEFRAME = "D1"      # big-picture chart. "D1" = daily. Use "H4" for a faster filter.
HTF_LOOKBACK = 250        # how many daily candles to pull (~1 trading year)
HTF_FAST_EMA = 20         # faster average (~20 days)
HTF_SLOW_EMA = 50         # slower average (~50 days)
HTF_FLAT_BAND = 0.001     # averages within 0.1% of price -> treat as FLAT (no clear trend)


@dataclass
class HTFTrend:
    timeframe: str
    direction: str         # "UP" | "DOWN" | "FLAT"
    fast_ema: float
    slow_ema: float
    last_price: float
    note: str


def _ema_last(closes: pd.Series, period: int) -> float:
    """Most recent value of the exponential moving average."""
    return float(closes.ewm(span=period, adjust=False).mean().iloc[-1])


def higher_tf_trend(provider, instrument: str) -> HTFTrend:
    """Pull the daily chart and return its trend direction."""
    market = provider.get_ohlcv(instrument, HTF_TIMEFRAME, lookback=HTF_LOOKBACK)
    closes = market.df["close"].astype(float)

    fast = _ema_last(closes, HTF_FAST_EMA)
    slow = _ema_last(closes, HTF_SLOW_EMA)
    price = float(closes.iloc[-1])

    gap = (fast - slow) / price if price else 0.0
    if gap > HTF_FLAT_BAND:
        direction = "UP"
    elif gap < -HTF_FLAT_BAND:
        direction = "DOWN"
    else:
        direction = "FLAT"

    arrow = ">" if fast >= slow else "<"
    return HTFTrend(
        timeframe=HTF_TIMEFRAME,
        direction=direction,
        fast_ema=round(fast, 5),
        slow_ema=round(slow, 5),
        last_price=round(price, 5),
        note=f"{HTF_TIMEFRAME}: EMA{HTF_FAST_EMA} {arrow} EMA{HTF_SLOW_EMA} -> {direction}",
    )


def trend_gate(provider, instrument: str, base_direction: str):
    """
    base_direction : "BUY" or "SELL" (what the 1-hour engine wants)
    returns        : (allowed: bool, htf: HTFTrend)

    BUY  allowed only if daily trend is UP
    SELL allowed only if daily trend is DOWN
    daily FLAT -> blocked (trend-following needs a trend)
    """
    htf = higher_tf_trend(provider, instrument)
    if base_direction == "BUY":
        allowed = (htf.direction == "UP")
    elif base_direction == "SELL":
        allowed = (htf.direction == "DOWN")
    else:
        allowed = False
    return allowed, htf


if __name__ == "__main__":
    from data import SyntheticMarketData
    import config

    provider = SyntheticMarketData(seed=5)
    for sym in config.INSTRUMENTS[:5]:
        for d in ("BUY", "SELL"):
            allowed, htf = trend_gate(provider, sym, d)
            print(f"{sym:7s} want {d:4s} | daily {htf.direction:4s} | allowed={allowed} | {htf.note}")