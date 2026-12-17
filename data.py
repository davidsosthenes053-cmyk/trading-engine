

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
import numpy as np
import pandas as pd


@dataclass
class Fundamentals:

    rate_path_diff_bps: float = 0.0

    data_surprise: float = 0.0

    growth_inflation_trend: float = 0.0

    notes: str = ""


@dataclass
class MarketData:
    instrument: str
    timeframe: str
    df: pd.DataFrame


class MarketDataProvider(ABC):
    @abstractmethod
    def get_ohlcv(self, instrument: str, timeframe: str, lookback: int) -> MarketData:
        ...


class FundamentalDataProvider(ABC):
    @abstractmethod
    def get_fundamentals(self, instrument: str) -> Fundamentals:
        ...


class SyntheticMarketData(MarketDataProvider):
    def __init__(self, seed: int = 0):
        self.seed = seed

    def get_ohlcv(self, instrument: str, timeframe: str, lookback: int = 300) -> MarketData:
        rng = np.random.default_rng(abs(hash((instrument, timeframe, self.seed))) % (2**32))
        drift = rng.uniform(-0.0008, 0.0008)
        vol = rng.uniform(0.004, 0.012)
        base_price = {"USDJPY": 150, "XAUUSD": 2300, "XAGUSD": 29,
                      "WTIUSD": 78, "BTCUSD": 68000}.get(instrument, 1.10)

        rets = rng.normal(drift, vol, lookback)
        close = base_price * np.cumprod(1 + rets)
        high = close * (1 + np.abs(rng.normal(0, vol / 2, lookback)))
        low = close * (1 - np.abs(rng.normal(0, vol / 2, lookback)))
        open_ = np.concatenate([[close[0]], close[:-1]])
        volume = np.abs(rng.normal(1000, 300, lookback)) * (1 + np.abs(rets) * 30)

        idx = pd.date_range(end=pd.Timestamp.utcnow(), periods=lookback, freq="h")
        df = pd.DataFrame(
            {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
            index=idx,
        )
        return MarketData(instrument=instrument, timeframe=timeframe, df=df)


class SyntheticFundamentals(FundamentalDataProvider):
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
