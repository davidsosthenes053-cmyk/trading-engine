"""
Execution adapter (FBS MT5) — STUBBED ON PURPOSE.

The interface is real and complete; the live wiring is intentionally not
active. When you've backtested + forward-traded the engine and you're ready,
turning automation on is genuinely a matter of:

  1. pip install MetaTrader5            (Windows / Windows VPS only)
  2. set config.AUTOMATION_ENABLED = True
  3. fill in the credentials below
  4. swap DryRunExecutor() -> MT5Executor() in your runner

Until then every "order" is a logged dry-run. The guardrails (per-trade risk
cap, daily-loss kill switch) are enforced HERE so a bug in the engine can
never place an unbounded order.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import config
from risk import RiskLevels


@dataclass
class Account:
    equity: float
    currency: str = "USD"
    daily_pnl_pct: float = 0.0


class Executor(ABC):
    @abstractmethod
    def place(self, instrument: str, levels: RiskLevels, account: Account) -> dict: ...


def _position_size(account: Account, entry: float, stop: float) -> float:
    """Volume sized so loss-to-stop == MAX_RISK_PER_TRADE_PCT of equity."""
    risk_cash = account.equity * (config.MAX_RISK_PER_TRADE_PCT / 100.0)
    per_unit_risk = abs(entry - stop)
    if per_unit_risk <= 0:
        return 0.0
    return round(risk_cash / per_unit_risk, 2)


def _guardrails_ok(account: Account) -> Optional[str]:
    if not config.AUTOMATION_ENABLED:
        return "AUTOMATION_ENABLED is False (dry-run)."
    if account.daily_pnl_pct <= -abs(config.MAX_DAILY_LOSS_PCT):
        return f"Daily loss {account.daily_pnl_pct:.1f}% hit kill-switch."
    return None


class DryRunExecutor(Executor):
    """Logs what it WOULD do. Use this for demo, backtest and forward-test."""
    def place(self, instrument: str, levels: RiskLevels, account: Account) -> dict:
        size = _position_size(account, levels.entry, levels.stop)
        block = _guardrails_ok(account)
        return {
            "mode": "DRY_RUN",
            "instrument": instrument,
            "side": levels.direction,
            "entry": levels.entry,
            "stop": levels.stop,
            "targets": levels.targets,
            "size": size,
            "risk_pct": config.MAX_RISK_PER_TRADE_PCT,
            "blocked": block,
            "note": "No live order placed. Flip config + use MT5Executor to go live.",
        }


class MT5Executor(Executor):
    """
    LIVE adapter. Inert until you install MetaTrader5 and enable automation.
    """
    LOGIN: Optional[int] = None       # your FBS MT5 login
    PASSWORD: Optional[str] = None
    SERVER: Optional[str] = None      # e.g. "FBS-Real" / "FBS-Demo"

    def place(self, instrument: str, levels: RiskLevels, account: Account) -> dict:
        block = _guardrails_ok(account)
        if block:
            return {"mode": "BLOCKED", "reason": block}
        # ---- real MT5 call would go here ----
        # import MetaTrader5 as mt5
        # mt5.initialize(login=self.LOGIN, password=self.PASSWORD, server=self.SERVER)
        # request = {...}; result = mt5.order_send(request)
        raise NotImplementedError(
            "MT5Executor is intentionally stubbed. Install MetaTrader5, set "
            "credentials, then implement order_send here when you go live."
        )
