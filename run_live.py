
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
STALE_ATR_MULT = 3.0

_htf_cache = {}
_locked = {}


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
    plan = _locked.get(sym)

    if plan is None:
        if (final_dir in ("BUY", "SELL") and thesis.risk
                and thesis.risk.status in ("ACTIONABLE", "PENDING_PULLBACK")):
            plan = _new_plan(final_dir, thesis)
            _locked[sym] = plan
        else:
            return None

    if plan["status"] == "WAITING":
        d, entry = plan["dir"], plan["entry"]
        if (d == "BUY" and price - entry > STALE_ATR_MULT * atr) or \
           (d == "SELL" and entry - price > STALE_ATR_MULT * atr):
            plan["status"], plan["reason"] = "INVALID", "missed (ran away)"
        elif (d == "BUY" and price <= entry) or (d == "SELL" and price >= entry):
            plan["status"] = "READY"
        return plan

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