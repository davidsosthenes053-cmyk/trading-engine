



from __future__ import annotations
from dataclasses import dataclass, field
from typing import List
import numpy as np
import pandas as pd

import config


@dataclass
class VolumeProfile:
    poc: float
    value_area_high: float
    value_area_low: float
    hvn_prices: List[float] = field(default_factory=list)
    lvn_prices: List[float] = field(default_factory=list)


@dataclass
class TechnicalReadout:
    instrument: str
    last_price: float
    atr: float
    trend_score: float
    momentum_score: float
    volume_score: float
    profile: VolumeProfile
    real_volume: bool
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
    close = df["close"]
    e_fast, e_mid, e_slow = _ema(close, 20), _ema(close, 50), _ema(close, 100)
    f, m, s = e_fast.iloc[-1], e_mid.iloc[-1], e_slow.iloc[-1]

    stack = 0
    stack += 1 if f > m else -1
    stack += 1 if m > s else -1

    slope = (e_slow.iloc[-1] - e_slow.iloc[-20]) / max(atr(df), 1e-9)
    slope_score = float(np.tanh(slope) )

    raw = (stack / 2) * 0.6 + slope_score * 0.4
    return float(np.clip(raw, -1, 1) * 100)


def momentum_score(df: pd.DataFrame, lookback: int = 20) -> float:
    close = df["close"]
    roc = (close.iloc[-1] / close.iloc[-lookback] - 1.0)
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
