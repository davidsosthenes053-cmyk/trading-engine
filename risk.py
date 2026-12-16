"""
Risk engine — quantitative SL / TP / R:R.

No "TP at yesterday's high". Every level is derived from numbers you can
defend out loud:

  Stop loss : entry -/+ (SL_ATR_MULT * ATR)
              -> a volatility-scaled stop, so the same % equity is risked on
                 a calm pair and a wild one. This is how desks size risk.

  Targets   : RR multiples of the stop distance (2R, 3R by default), and —
              if SNAP_TP_TO_VOLUME_NODE — snapped to the nearest opposing
              volume node (LVN/HVN) when one sits close to that RR level.
              So the target is "the next structural volume shelf at ~2R",
              not a line you drew because it felt right.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional
import numpy as np

import config
from technical import VolumeProfile


@dataclass
class RiskLevels:
    direction: str           # "BUY" or "SELL"
    entry: float
    stop: float
    targets: List[float]
    rr_at_targets: List[float]
    reasons: List[str] = field(default_factory=list)


def _nearest_node(price: float, nodes: List[float], above: bool) -> Optional[float]:
    cand = [n for n in nodes if (n > price) == above]
    if not cand:
        return None
    return min(cand, key=lambda n: abs(n - price))


def compute(direction: str, entry: float, atr: float,
            profile: VolumeProfile) -> RiskLevels:
    sign = 1 if direction == "BUY" else -1
    risk = config.SL_ATR_MULT * atr
    stop = entry - sign * risk

    reasons = [
        f"Stop = entry {sign and ''}{entry:.4f} {'-' if sign>0 else '+'} "
        f"{config.SL_ATR_MULT}×ATR({atr:.4f}) = {stop:.4f}  "
        f"(volatility-scaled, not a chart line)",
    ]

    targets, rrs = [], []
    # opposing volume nodes used as structural target candidates
    node_pool = profile.lvn_prices + profile.hvn_prices + [
        profile.value_area_high, profile.value_area_low, profile.poc
    ]

    for rr in config.TP_RR_TARGETS:
        raw_tp = entry + sign * rr * risk
        tp = raw_tp
        if config.SNAP_TP_TO_VOLUME_NODE:
            node = _nearest_node(entry, node_pool, above=(sign > 0))
            # snap only if a node sits within 0.5R of the RR target
            if node is not None and abs(node - raw_tp) <= 0.5 * risk:
                tp = node
                reasons.append(
                    f"TP{len(targets)+1} snapped to volume node {tp:.4f} "
                    f"(structural shelf near {rr:.1f}R)"
                )
        achieved_rr = abs(tp - entry) / max(risk, 1e-9)
        targets.append(round(tp, 5))
        rrs.append(round(achieved_rr, 2))
        if tp == raw_tp:
            reasons.append(f"TP{len(targets)} = {rr:.1f}R = {tp:.4f}")

    return RiskLevels(direction=direction, entry=round(entry, 5),
                      stop=round(stop, 5), targets=targets,
                      rr_at_targets=rrs, reasons=reasons)
