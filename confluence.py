"""
Confluence engine — the single thesis.

Combines the macro bias and the technical readout into ONE decision:
BUY / SELL / WAIT  (HOLD is reserved for when a position already exists —
see note below). It also enforces the rule we agreed on:

    Macro sets DIRECTION. Technicals must AGREE for a trade to fire.
    If they conflict -> WAIT, no matter how strong either side is.

This is the "checkbox" you described, made rigorous: independent inputs that
must align, not a dozen subjective signals stacked until you feel confident.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional

import config
from macro import MacroReadout
from technical import TechnicalReadout
from risk import compute as compute_risk, RiskLevels


@dataclass
class Thesis:
    instrument: str
    decision: str            # BUY / SELL / WAIT / HOLD
    conviction: str          # weak / moderate / strong
    score: float             # signed -100..+100
    macro_score: float
    technical_score: float
    agreement: bool
    risk: Optional[RiskLevels]
    reasons: List[str] = field(default_factory=list)


def _sign(x: float) -> int:
    return 1 if x > 0 else -1 if x < 0 else 0


def build(macro: MacroReadout, tech: TechnicalReadout,
          in_position: Optional[str] = None) -> Thesis:
    score = (macro.score * config.WEIGHT_MACRO
             + tech.composite * config.WEIGHT_TECHNICAL)

    agreement = _sign(macro.score) == _sign(tech.composite) and _sign(macro.score) != 0

    reasons: List[str] = []
    reasons += ["── MACRO ──"] + macro.reasons
    reasons += ["── TECHNICAL ──"] + tech.reasons
    reasons += ["── CONFLUENCE ──"]
    reasons.append(
        f"Weighted score = macro {macro.score:+.0f}×{config.WEIGHT_MACRO} "
        f"+ technical {tech.composite:+.0f}×{config.WEIGHT_TECHNICAL} = {score:+.0f}"
    )

    # ---- decision logic ----
    decision = "WAIT"
    if config.REQUIRE_TREND_AGREEMENT and not agreement:
        reasons.append("Macro and technical DISAGREE on direction → WAIT (no trade).")
    elif abs(score) < config.WAIT_BAND:
        reasons.append(f"|score| {abs(score):.0f} < WAIT band {config.WAIT_BAND:.0f} → WAIT (low conviction).")
    else:
        decision = "BUY" if score > 0 else "SELL"
        reasons.append(f"Macro & technical agree, conviction clears the band → {decision}.")

    conviction = ("strong" if abs(score) >= config.STRONG_BAND
                  else "moderate" if abs(score) >= config.WAIT_BAND
                  else "weak")

    # ---- position-management overlay (HOLD) ----
    if in_position:
        if decision == "WAIT" or decision == in_position:
            decision = "HOLD"
            reasons.append(f"Already {in_position}; thesis still supports it → HOLD.")
        else:
            reasons.append(f"Open {in_position} but thesis flipped → EXIT signal ({decision}).")

    # ---- attach quantitative risk levels only when entering ----
    risk = None
    if decision in ("BUY", "SELL"):
        risk = compute_risk(decision, tech.last_price, tech.atr, tech.profile)

    return Thesis(
        instrument=macro.instrument, decision=decision, conviction=conviction,
        score=round(score, 1), macro_score=round(macro.score, 1),
        technical_score=round(tech.composite, 1), agreement=agreement,
        risk=risk, reasons=reasons,
    )
