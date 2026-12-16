"""
backtest.py — walk-forward backtest of the TECHNICAL + RISK engine.

Tests the systematic, point-in-time part: technical.analyze signal + risk.compute
entry/stop/target, over real price history. Does NOT use the macro table (current
snapshot -> look-ahead if applied to the past) or your news overlay. Answers one
honest question: does the mechanical technical+risk core have an edge before you
add macro judgement on top?

No look-ahead: at decision bar i, signal+levels use only bars[:i+1]; the trade is
simulated on bars after i. Fills: each taken trade is a LIMIT at the structural
entry shelf, filled only if price reaches it within PULLBACK_WAIT_BARS. Costs:
COST_ATR_FRACTION * ATR per side on entry AND exit. R is computed from actual
entry/stop/exit prices (stop-out ~ -1R, slightly worse after cost).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List
import numpy as np
import pandas as pd

import config
from data import MarketData
from technical import analyze
import risk

WARMUP = 150
MAX_HOLD_BARS = 120
PULLBACK_WAIT_BARS = 30
SPREAD = {
    "EURUSD": 0.00010, "GBPUSD": 0.00012, "USDCHF": 0.00010, "AUDUSD": 0.00012,
    "USDCAD": 0.00010, "NZDUSD": 0.00012, "EURGBP": 0.00012,
    "USDJPY": 0.010, "EURJPY": 0.016, "GBPJPY": 0.016, "AUDJPY": 0.016, "CADJPY": 0.018,
    "EURAUD": 0.00016, "GBPAUD": 0.00018,
    "XAUUSD": 0.30,    # <-- SET your real FBS gold spread (ask - bid)
    "XAGUSD": 0.030,   # <-- SET silver
    "BTCUSD": 20.0,    # <-- SET bitcoin
}
DEFAULT_SPREAD = 0.00015
STEP = 1


@dataclass
class Trade:
    direction: str
    entry: float
    stop: float
    target: float
    fill_bar: int
    exit_bar: int
    exit_price: float
    r_multiple: float
    outcome: str  # WIN | LOSS | TIMEOUT


@dataclass
class BacktestResult:
    instrument: str
    bars: int
    trades: List[Trade] = field(default_factory=list)

    def metrics(self) -> dict:
        t = self.trades
        n = len(t)
        if n == 0:
            return {"trades": 0}
        rs = np.array([x.r_multiple for x in t])
        wins, losses = rs[rs > 0], rs[rs <= 0]
        gross_win, gross_loss = wins.sum(), -losses.sum()
        eq = np.cumsum(rs)
        peak = np.maximum.accumulate(eq)
        max_dd = float((peak - eq).max())
        return {
            "trades": n,
            "win_rate_pct": round(100 * len(wins) / n, 1),
            "expectancy_R": round(float(rs.mean()), 3),
            "total_R": round(float(rs.sum()), 2),
            "profit_factor": round(float(gross_win / gross_loss), 2) if gross_loss > 0 else float("inf"),
            "avg_win_R": round(float(wins.mean()), 2) if len(wins) else 0.0,
            "avg_loss_R": round(float(losses.mean()), 2) if len(losses) else 0.0,
            "max_drawdown_R": round(max_dd, 2),
        }


def _simulate(df, fill_idx, direction, entry, stop, target, cost):
    end = min(len(df) - 1, fill_idx + MAX_HOLD_BARS)
    for j in range(fill_idx, end + 1):
        hi, lo = df["high"].iloc[j], df["low"].iloc[j]
        if direction == "BUY":
            if lo <= stop:
                return j, stop - cost, "LOSS"      # bar spans both -> stop first (conservative)
            if hi >= target:
                return j, target - cost, "WIN"
        else:
            if hi >= stop:
                return j, stop + cost, "LOSS"
            if lo <= target:
                return j, target + cost, "WIN"
    px = float(df["close"].iloc[end])
    px = px - cost if direction == "BUY" else px + cost
    return end, px, "TIMEOUT"


def run_backtest(market: MarketData) -> BacktestResult:
    df = market.df.reset_index(drop=True)
    n = len(df)
    res = BacktestResult(instrument=market.instrument, bars=n)

    i = WARMUP
    while i < n - 1:
        sub = MarketData(market.instrument, market.timeframe, df.iloc[: i + 1])
        tr = analyze(sub)
        comp = tr.composite

        if comp >= config.WAIT_BAND:
            direction = "BUY"
        elif comp <= -config.WAIT_BAND:
            direction = "SELL"
        else:
            i += STEP
            continue

        rl = risk.compute(direction, tr.last_price, tr.atr, tr.profile)
        if rl.status in ("POOR_RR", "STALE") or not rl.targets:
            i += STEP
            continue

        entry, stop, target = rl.entry, rl.stop, rl.targets[0]
        risk_per_unit = abs(entry - stop)
        if risk_per_unit < 1e-9:
            i += STEP
            continue

        fill_idx = None
        wait_end = min(n - 1, i + PULLBACK_WAIT_BARS)
        for j in range(i + 1, wait_end + 1):
            hi, lo = df["high"].iloc[j], df["low"].iloc[j]
            if (direction == "BUY" and lo <= entry) or (direction == "SELL" and hi >= entry):
                fill_idx = j
                break
        if fill_idx is None:
            i += STEP
            continue

        cost = SPREAD.get(market.instrument, DEFAULT_SPREAD) / 2.0
        eff_entry = entry + cost if direction == "BUY" else entry - cost
        exit_idx, exit_px, outcome = _simulate(df, fill_idx, direction, entry, stop, target, cost)
        r = (exit_px - eff_entry) / risk_per_unit if direction == "BUY" else (eff_entry - exit_px) / risk_per_unit

        res.trades.append(Trade(direction, entry, stop, target, fill_idx,
                                exit_idx, round(exit_px, 5), round(float(r), 3), outcome))
        i = exit_idx + 1

    return res


if __name__ == "__main__":
    from mt5_provider import MT5MarketData
    provider = MT5MarketData()

    def _fmt(m):
        if m.get("trades", 0) == 0:
            return f"{'-':>6s} {'-':>6s} {'-':>5s} {0:>4d}"
        return (f"{m['expectancy_R']:>6.3f} {m['profit_factor']:>6.2f} "
                f"{m['win_rate_pct']:>5.1f} {m['trades']:>4d}")

    print(f"{'instrument':9s} | {'OLDexp':>6s} {'OLDpf':>6s} {'OLDw%':>5s} {'OLDn':>4s} "
          f"| {'NEWexp':>6s} {'NEWpf':>6s} {'NEWw%':>5s} {'NEWn':>4s}")
    for sym in config.INSTRUMENTS:
        try:
            full = provider.get_ohlcv(sym, "H1", lookback=10000)
            df = full.df
            mid = len(df) // 2
            mo = run_backtest(MarketData(sym, "H1", df.iloc[:mid])).metrics()
            mn = run_backtest(MarketData(sym, "H1", df.iloc[mid:])).metrics()
            print(f"{sym:9s} | {_fmt(mo)} | {_fmt(mn)}")
        except Exception as e:
            print(f"{sym:9s} | ERROR: {e}")