



from __future__ import annotations
from dataclasses import dataclass, field
from typing import List
import numpy as np

import config
from data import Fundamentals


@dataclass
class MacroReadout:
    instrument: str
    score: float
    reasons: List[str] = field(default_factory=list)


def score(instrument: str, f: Fundamentals) -> MacroReadout:
    w = config.MACRO_SUBWEIGHTS

    rate_component = float(np.tanh(f.rate_path_diff_bps / 50.0))
    surprise_component = float(np.clip(f.data_surprise, -1, 1))
    trend_component = float(np.clip(f.growth_inflation_trend, -1, 1))

    raw = (
        rate_component * w["rate_path_differential"]
        + surprise_component * w["data_surprise"]
        + trend_component * w["growth_inflation_trend"]
    )
    s = float(np.clip(raw, -1, 1) * 100)

    direction = "bullish" if s > 0 else "bearish" if s < 0 else "neutral"
    reasons = [
        f"Rate-path differential: {f.rate_path_diff_bps:+.0f}bps expected "
        f"({'supports base' if rate_component>0 else 'pressures base'}, "
        f"contributes {rate_component*w['rate_path_differential']*100:+.0f})",
        f"Data surprise (NFP/CPI/GDP/unemployment): {surprise_component:+.2f} "
        f"(contributes {surprise_component*w['data_surprise']*100:+.0f})",
        f"Growth/inflation backdrop: {trend_component:+.2f} "
        f"(contributes {trend_component*w['growth_inflation_trend']*100:+.0f})",
        f"=> Macro bias {direction} ({s:+.0f}). {f.notes}",
    ]
    return MacroReadout(instrument=instrument, score=s, reasons=reasons)
