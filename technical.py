"""
Technical engine — purely quantitative.

No drawn lines, no "the OB must be below", no equal-high/low guessing.
Everything here is a number derived from price/volume:

  - ATR              : volatility (drives stops + position sizing)
  - EMA trend state  : multi-EMA alignment + slope  -> signed trend score
  - momentum         : rate of change               -> signed momentum score
  - volume profile   : POC / value area / HVN / LVN -> REAL zones from volume

The "liquidity zones" you wanted are the volume nodes:
  HVN (High Volume Node) = price accepted = support/resistance shelf
  LVN (Low Volume Node)  = price rejected = inefficiency / clean target
  POC (Point of Control) = single most-traded price = magnet / fair value
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List
import numpy as np
import pandas as pd

import config


@dataclass
class VolumeProfile:
    poc: float                 # price with the most volume
    value_area_high: float     # top of 70% volume area
    value_area_low: float      # bottom of 70% volume area
    hvn_prices: List[float] = field(default_factory=list)  # support/resistance shelves
    lvn_prices: List[float] = field(default_factory=list)  # inefficiency / targets


@dataclass
class TechnicalReadout:
    instrument: str
    last_price: float
    atr: float
    trend_score: float       # -100..+100  (sign = direction)
    momentum_score: float    # -100..+100
    volume_score: float      # -100..+100  (price vs POC)
    profile: VolumeProfile
    real_volume: bool        # False for spot FX (tick proxy) -> weaker
    reasons: List[str] = field(default_factory=list)

    @property
    def composite(self) -> float:
        w = config.TECH_SUBWEIGHTS
        return (
            self.trend_score * w["trend"]
            + self.momentum_score * w["momentum"]
            + self.volume_score * w["volume_location"]
        )


def atr(df: pd.DataFrame, period: int = config.ATR_PERIOD) -> float:
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    return float(tr.rolling(period).mean().iloc[-1])


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def trend_score(df: pd.DataFrame) -> float:
    """EMA(20/50/100) alignment + slope of the slow EMA. Signed -100..+100."""
    close = df["close"]
    e_fast, e_mid, e_slow = _ema(close, 20), _ema(close, 50), _ema(close, 100)
    f, m, s = e_fast.iloc[-1], e_mid.iloc[-1], e_slow.iloc[-1]

    # Stacking: +1 each for fast>mid, mid>slow ; mirror for downtrend
    stack = 0
    stack += 1 if f > m else -1
    stack += 1 if m > s else -1

    # Slope of slow EMA over last 20 bars, normalized by ATR
    slope = (e_slow.iloc[-1] - e_slow.iloc[-20]) / max(atr(df), 1e-9)
    slope_score = float(np.tanh(slope) )  # -1..+1

    raw = (stack / 2) * 0.6 + slope_score * 0.4  # -1..+1
    return float(np.clip(raw, -1, 1) * 100)


def momentum_score(df: pd.DataFrame, lookback: int = 20) -> float:
    close = df["close"]
    roc = (close.iloc[-1] / close.iloc[-lookback] - 1.0)
    # normalize by recent volatility of returns
    vol = close.pct_change().rolling(lookback).std().iloc[-1]
    z = roc / (vol * np.sqrt(lookback) + 1e-9)
    return float(np.clip(np.tanh(z), -1, 1) * 100)


def volume_profile(df: pd.DataFrame, bins: int = 30) -> VolumeProfile:
    prices = df["close"].to_numpy()
    vols = df["volume"].to_numpy()
    lo, hi = prices.min(), prices.max()
    edges = np.linspace(lo, hi, bins + 1)
    centers = (edges[:-1] + edges[1:]) / 2
    idx = np.clip(np.digitize(prices, edges) - 1, 0, bins - 1)
    vol_at = np.zeros(bins)
    np.add.at(vol_at, idx, vols)

    poc = float(centers[vol_at.argmax()])

    # Value area = smallest set of bins around POC holding 70% of volume
    order = np.argsort(vol_at)[::-1]
    target = vol_at.sum() * 0.70
    cum, chosen = 0.0, []
    for b in order:
        cum += vol_at[b]
        chosen.append(b)
        if cum >= target:
            break
    va_prices = centers[chosen]
    vah, val = float(va_prices.max()), float(va_prices.min())

    # HVN = local maxima of the volume distribution ; LVN = local minima
    hvn, lvn = [], []
    for i in range(1, bins - 1):
        if vol_at[i] > vol_at[i - 1] and vol_at[i] > vol_at[i + 1]:
            hvn.append(float(centers[i]))
        if vol_at[i] < vol_at[i - 1] and vol_at[i] < vol_at[i + 1]:
            lvn.append(float(centers[i]))

    return VolumeProfile(poc=poc, value_area_high=vah, value_area_low=val,
                         hvn_prices=hvn, lvn_prices=lvn)


def analyze(market) -> TechnicalReadout:
    df = market.df
    last = float(df["close"].iloc[-1])
    prof = volume_profile(df)
    a = atr(df)
    ts = trend_score(df)
    ms = momentum_score(df)

    # Volume location score: above POC = bullish acceptance, below = bearish
    vs = float(np.clip((last - prof.poc) / max(a, 1e-9), -1, 1) * 100)

    real_vol = market.instrument in config.REAL_VOLUME_INSTRUMENTS
    reasons = [
        f"Trend: EMA20/50/100 {'aligned up' if ts>0 else 'aligned down' if ts<0 else 'flat'} (score {ts:+.0f})",
        f"Momentum: {ms:+.0f} (vol-normalized rate of change)",
        f"Volume location: price is {'above' if last>prof.poc else 'below'} POC {prof.poc:.4f} (score {vs:+.0f})",
        f"Key volume zones — POC {prof.poc:.4f}, value area {prof.value_area_low:.4f}–{prof.value_area_high:.4f}",
    ]
    if not real_vol:
        reasons.append("NOTE: spot FX — volume is a tick-count proxy, weight it lightly.")

    return TechnicalReadout(
        instrument=market.instrument, last_price=last, atr=a,
        trend_score=ts, momentum_score=ms, volume_score=vs,
        profile=prof, real_volume=real_vol, reasons=reasons,
    )
