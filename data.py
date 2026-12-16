"""
Data layer.

Two parts:
  1. Abstract interfaces — the contract your LIVE feeds implement later
     (Twelve Data / FMP for prices+fundamentals, MT5 for account/prices).
     The engine only ever talks to these interfaces, so swapping synthetic
     data for live data is a one-line change in run_demo / your app.
  2. A synthetic generator so the engine RUNS and is testable right now,
     before you've wired any API keys.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
import numpy as np
import pandas as pd


# ===========================================================================
# Fundamentals data structure — the inputs you named, made explicit.
# ===========================================================================
@dataclass
class Fundamentals:
    """
    Per-instrument fundamental snapshot. For an FX pair these are framed as
    BASE vs QUOTE economy. For commodities/crypto, 'quote' is USD.

    All 'surprise' fields are (actual - consensus), normalized so + = hawkish
    / supportive for the BASE currency. This encodes the single most important
    idea: markets move on the SURPRISE vs expectation, not the raw level.
    """
    # Expected policy path differential (bps the market prices over next ~12m).
    # +ve => base expected to out-hike quote => bullish base.
    rate_path_diff_bps: float = 0.0

    # Data-surprise composite for the base economy (-1..+1), built from
    # NFP / CPI / GDP / unemployment beats vs consensus.
    data_surprise: float = 0.0

    # Slower backdrop: growth & inflation momentum of base vs quote (-1..+1).
    growth_inflation_trend: float = 0.0

    # Free text the live layer can attach for the "why" (e.g. "Fed held, ECB cut 25bp")
    notes: str = ""


@dataclass
class MarketData:
    """OHLCV for one instrument on one timeframe."""
    instrument: str
    timeframe: str
    df: pd.DataFrame  # columns: open, high, low, close, volume ; index = time


# ===========================================================================
# Interfaces — implement these with Twelve Data / FMP / MT5 later.
# ===========================================================================
class MarketDataProvider(ABC):
    @abstractmethod
    def get_ohlcv(self, instrument: str, timeframe: str, lookback: int) -> MarketData:
        ...


class FundamentalDataProvider(ABC):
    @abstractmethod
    def get_fundamentals(self, instrument: str) -> Fundamentals:
        ...


# ===========================================================================
# Synthetic implementations — for testing the engine NOW.
# ===========================================================================
class SyntheticMarketData(MarketDataProvider):
    def __init__(self, seed: int = 0):
        self.seed = seed

    def get_ohlcv(self, instrument: str, timeframe: str, lookback: int = 300) -> MarketData:
        rng = np.random.default_rng(abs(hash((instrument, timeframe, self.seed))) % (2**32))
        # Give different instruments different regimes so output isn't uniform.
        drift = rng.uniform(-0.0008, 0.0008)
        vol = rng.uniform(0.004, 0.012)
        base_price = {"USDJPY": 150, "XAUUSD": 2300, "XAGUSD": 29,
                      "WTIUSD": 78, "BTCUSD": 68000}.get(instrument, 1.10)

        rets = rng.normal(drift, vol, lookback)
        close = base_price * np.cumprod(1 + rets)
        high = close * (1 + np.abs(rng.normal(0, vol / 2, lookback)))
        low = close * (1 - np.abs(rng.normal(0, vol / 2, lookback)))
        open_ = np.concatenate([[close[0]], close[:-1]])
        # Volume clusters around certain price areas (creates real HVN/LVN structure)
        volume = np.abs(rng.normal(1000, 300, lookback)) * (1 + np.abs(rets) * 30)

        idx = pd.date_range(end=pd.Timestamp.utcnow(), periods=lookback, freq="h")
        df = pd.DataFrame(
            {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
            index=idx,
        )
        return MarketData(instrument=instrument, timeframe=timeframe, df=df)


class SyntheticFundamentals(FundamentalDataProvider):
    """Mock fundamentals. Replace with FMP/Trading Economics fetch later."""
    def __init__(self, seed: int = 0):
        self.seed = seed

    def get_fundamentals(self, instrument: str) -> Fundamentals:
        rng = np.random.default_rng(abs(hash((instrument, "fund", self.seed))) % (2**32))
        return Fundamentals(
            rate_path_diff_bps=float(rng.uniform(-60, 60)),
            data_surprise=float(rng.uniform(-1, 1)),
            growth_inflation_trend=float(rng.uniform(-1, 1)),
            notes="[synthetic] live layer attaches real CB / data context here",
        )
