
from __future__ import annotations
from dataclasses import dataclass
import pandas as pd

HTF_TIMEFRAME = "D1"
HTF_LOOKBACK = 250
HTF_FAST_EMA = 20
HTF_SLOW_EMA = 50
HTF_FLAT_BAND = 0.001


@dataclass
class HTFTrend:
    timeframe: str
    direction: str
    fast_ema: float
    slow_ema: float
    last_price: float
    note: str


def _ema_last(closes: pd.Series, period: int) -> float:
    return float(closes.ewm(span=period, adjust=False).mean().iloc[-1])


def higher_tf_trend(provider, instrument: str) -> HTFTrend:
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