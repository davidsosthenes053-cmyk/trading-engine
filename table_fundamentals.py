"""
TableFundamentals — turns the manual table into a Fundamentals snapshot per
instrument: rate differential (bps) + per-currency econ lean. Same interface
as the synthetic provider, so swapping it in is one line in run_live.py.

data_surprise = 0.0 — actual-vs-consensus is YOUR job (real-time news).

Non-FX honesty:
  XAU/XAGUSD : no policy rate. Proxy ONLY = -(USD econ lean): strong dollar
               pressures metals, weak dollar supports them. A hint, not a thesis.
  BTCUSD     : rate table gives no real macro view (risk/flow driven) ->
               returns NEUTRAL on purpose; technicals + your read drive it.
"""

from __future__ import annotations
import numpy as np

import config
from data import Fundamentals, FundamentalDataProvider
from fundamentals import CURRENCY_DATA

METALS = {"XAUUSD", "XAGUSD"}
CRYPTO = {"BTCUSD"}


def _split_pair(instrument: str):
    return instrument[:3], instrument[3:]


def _econ_lean(code: str) -> float:
    """Per-currency lean in -1..+1. + = hawkish/supportive. Averages present components."""
    d = CURRENCY_DATA[code]
    parts = []
    if "cpi" in d:
        parts.append(np.tanh((d["cpi"] - config.CPI_TARGET) / config.CPI_SCALE))
    if "gdp" in d:
        parts.append(np.tanh((d["gdp"] - config.GDP_TREND) / config.GDP_SCALE))
    if "unemployment" in d:
        parts.append(np.tanh((config.UNEMP_NEUTRAL - d["unemployment"]) / config.UNEMP_SCALE))
    if "nfp" in d:
        parts.append(np.tanh((d["nfp"] - config.NFP_NEUTRAL) / config.NFP_SCALE))
    return float(np.mean(parts)) if parts else 0.0


class TableFundamentals(FundamentalDataProvider):
    def get_fundamentals(self, instrument: str) -> Fundamentals:
        if instrument in CRYPTO:
            return Fundamentals(notes="[table] BTC macro neutral; technicals + your read drive it")

        # ----- Metals: no policy rate -> macro not applicable, you handle it -----
        if instrument in METALS:
            return Fundamentals(
                rate_path_diff_bps=0.0,
                data_surprise=0.0,
                growth_inflation_trend=0.0,
                notes=f"[table] {instrument}: macro not applicable (no rate); you handle macro manually",
            )

        base, quote = _split_pair(instrument)
        if base not in CURRENCY_DATA or quote not in CURRENCY_DATA:
            return Fundamentals(notes=f"[table] {instrument}: missing currency data, macro neutral")

        rate_diff_bps = (CURRENCY_DATA[base]["policy_rate"]
                         - CURRENCY_DATA[quote]["policy_rate"]) * 100.0
        trend = float(np.clip(_econ_lean(base) - _econ_lean(quote), -1, 1))
        return Fundamentals(
            rate_path_diff_bps=float(rate_diff_bps),
            growth_inflation_trend=trend,
            notes=f"[table] {base} vs {quote}: rate diff {rate_diff_bps:+.0f}bps, econ lean {trend:+.2f}",
        )