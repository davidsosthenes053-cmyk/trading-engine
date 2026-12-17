
from __future__ import annotations
import MetaTrader5 as mt5
import pandas as pd

from data import MarketDataProvider, MarketData

_TF = {
    "M1": mt5.TIMEFRAME_M1, "M3": mt5.TIMEFRAME_M3, "M5": mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15, "M30": mt5.TIMEFRAME_M30,
    "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4,
    "D1": mt5.TIMEFRAME_D1, "W1": mt5.TIMEFRAME_W1,
}

SYMBOL_OVERRIDES = {
}


def _broker_symbol(instrument: str) -> str:
    return SYMBOL_OVERRIDES.get(instrument, instrument)


class MT5MarketData(MarketDataProvider):
    def __init__(self):
        if not mt5.initialize():
            raise RuntimeError(
                f"MT5 initialize() failed: {mt5.last_error()}. "
                "Is the MT5 terminal open and logged into FBS?"
            )
        self.throttle = 0.0

    def get_ohlcv(self, instrument: str, timeframe: str, lookback: int = 300) -> MarketData:
        sym = _broker_symbol(instrument)
        tf = _TF.get(timeframe, mt5.TIMEFRAME_H1)

        if not mt5.symbol_select(sym, True):
            raise RuntimeError(f"Symbol {sym} not found in Market Watch.")

        rates = mt5.copy_rates_from_pos(sym, tf, 0, lookback)
        if rates is None or len(rates) == 0:
            raise RuntimeError(f"No data for {sym} {timeframe}: {mt5.last_error()}")

        df = pd.DataFrame(rates)
        df["datetime"] = pd.to_datetime(df["time"], unit="s")
        if "real_volume" in df.columns and df["real_volume"].sum() > 0:
            df["volume"] = df["real_volume"]
        else:
            df["volume"] = df["tick_volume"]
        df = df.set_index("datetime").sort_index()
        df = df[["open", "high", "low", "close", "volume"]]
        return MarketData(instrument=instrument, timeframe=timeframe, df=df)

    def shutdown(self):
        mt5.shutdown()