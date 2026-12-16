"""
Live runner — real-time view from FBS MT5, daily-trend filtered, with STATIC plans.

Prices tick live, but once a setup fires its entry/SL/TP are LOCKED and shown
frozen until the plan resolves. Each locked plan carries a status:
    WAITING  - price hasn't reached your locked entry yet
    READY    - price has reached your entry (enter now if you're taking it)
    INVALID  - you missed it: price ran away from your entry before filling -> drop it
A locked plan resets once the engine goes back to WAIT, freeing a fresh setup.
Macro is off (USE_MACRO=False) and has NO effect; flip it on in config when wanted.
"""

import os
import time
import config
from mt5_provider import MT5MarketData
from table_fundamentals import TableFundamentals
from technical import analyze
from macro import score as macro_score
from confluence import build
from multitimeframe import higher_tf_trend

REFRESH_SECONDS = 3
HTF_REFRESH_SECONDS = 300
STALE_ATR_MULT = 3.0          # how far price may run from entry before "missed"

_htf_cache = {}               # sym -> (timestamp, HTFTrend)
_locked = {}                  # sym -> locked plan dict


def clear():
    os.system("cls" if os.name == "nt" else "clear")


def get_trend(md, sym):
    now = time.time()
    cached = _htf_cache.get(sym)
    if cached and now - cached[0] < HTF_REFRESH_SECONDS:
        return cached[1]
    htf = higher_tf_trend(md, sym)
    _htf_cache[sym] = (now, htf)
    return htf


def _new_plan(direction, thesis):
    r = thesis.risk
    return {
        "dir": direction,
        "entry": r.entry, "stop": r.stop,
        "targets": r.targets, "rr": r.rr_at_targets,
        "score": thesis.score,
        "status": "WAITING", "reason": "",
    }


def update_lock(sym, final_dir, thesis, price, atr):
    """Create / maintain the STATIC locked plan for a symbol. Returns plan or None."""
    plan = _locked.get(sym)

    # no active plan -> try to lock a fresh, usable setup
    if plan is None:
        if (final_dir in ("BUY", "SELL") and thesis.risk
                and thesis.risk.status in ("ACTIONABLE", "PENDING_PULLBACK")):
            plan = _new_plan(final_dir, thesis)
            _locked[sym] = plan
        else:
            return None

    # evaluate status (covers freshly-locked and existing WAITING plans)
    if plan["status"] == "WAITING":
        d, entry = plan["dir"], plan["entry"]
        # price ran away from the entry (missed it)?
        if (d == "BUY" and price - entry > STALE_ATR_MULT * atr) or \
           (d == "SELL" and entry - price > STALE_ATR_MULT * atr):
            plan["status"], plan["reason"] = "INVALID", "missed (ran away)"
        # reached entry?
        elif (d == "BUY" and price <= entry) or (d == "SELL" and price >= entry):
            plan["status"] = "READY"
        return plan

    # READY or INVALID -> keep showing; reset when the engine goes neutral
    if final_dir == "WAIT":
        _locked.pop(sym, None)
        return None
    return plan


def scan(md, fd):
    rows = []
    for sym in config.INSTRUMENTS:
        try:
            market = md.get_ohlcv(sym, "H1", lookback=300)
        except Exception as e:
            rows.append(f"{sym:8s} ERROR: {e}")
            continue
        tech = analyze(market)
        macro = macro_score(sym, fd.get_fundamentals(sym))
        thesis = build(macro, tech)

        # daily-trend gate
        decision = thesis.decision
        gate_note = ""
        if decision in ("BUY", "SELL"):
            htf = get_trend(md, sym)
            allowed = (decision == "BUY" and htf.direction == "UP") or \
                      (decision == "SELL" and htf.direction == "DOWN")
            if allowed:
                gate_note = f"  D1:{htf.direction}"
            else:
                gate_note = f"  <gated: daily {htf.direction}>"
                decision = "WAIT"

        price = tech.last_price
        plan = update_lock(sym, decision, thesis, price, tech.atr)

        rows.append(f"{sym:8s} {decision:5s} {thesis.score:+6.1f}  price {price:>11.5f}  "
                    f"tech {thesis.technical_score:+6.1f}  macro {thesis.macro_score:+6.1f}{gate_note}")

        # static locked plan line (frozen entry/SL/TP + status)
        if plan:
            tag = plan["status"] if plan["status"] != "INVALID" else f"INVALID: {plan['reason']}"
            rows.append(f"         [{plan['dir']}] entry {plan['entry']}  SL {plan['stop']}  "
                        f"TP1 {plan['targets'][0]}({plan['rr'][0]}R)  "
                        f"TP2 {plan['targets'][1]}({plan['rr'][1]}R)  <<{tag}>>")
    return rows


def run():
    md = MT5MarketData()
    fd = TableFundamentals()
    try:
        while True:
            rows = scan(md, fd)
            clear()
            print(time.strftime("LIVE  %H:%M:%S") + "   (static plans · daily-filtered · forward-test only · Ctrl+C)")
            print("=" * 78)
            print("\n".join(rows))
            time.sleep(REFRESH_SECONDS)
    except KeyboardInterrupt:
        md.shutdown()
        print("Stopped.")


if __name__ == "__main__":
    run()