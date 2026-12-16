"""
End-to-end demo.

Runs the FULL pipeline on synthetic data so you can see the engine actually
produce a thesis:

    fundamentals --> macro score
    OHLCV        --> technical readout (trend / momentum / volume zones)
                 --> confluence --> BUY/SELL/WAIT + quantitative SL/TP
                 --> (dry-run) execution sizing

Swap SyntheticMarketData/SyntheticFundamentals for your live providers and the
exact same pipeline runs on real data.
"""

import config
from data import SyntheticMarketData, SyntheticFundamentals
from technical import analyze
from macro import score as macro_score
from confluence import build
from execution import DryRunExecutor, Account


def run(instruments, seed=7):
    md = SyntheticMarketData(seed=seed)
    fd = SyntheticFundamentals(seed=seed)
    execu = DryRunExecutor()
    account = Account(equity=5000.0)

    for sym in instruments:
        market = md.get_ohlcv(sym, "H1", lookback=300)
        fundamentals = fd.get_fundamentals(sym)

        tech = analyze(market)
        macro = macro_score(sym, fundamentals)
        thesis = build(macro, tech)

        print("=" * 70)
        print(f" {sym}   ->   {thesis.decision}  ({thesis.conviction}, "
              f"score {thesis.score:+.0f})")
        print(f"   macro {thesis.macro_score:+.0f} | technical "
              f"{thesis.technical_score:+.0f} | agree={thesis.agreement}")
        print("-" * 70)
        for r in thesis.reasons:
            print("   " + r)
        if thesis.risk:
            print("   ── RISK (quantitative) ──")
            print(f"   entry {thesis.risk.entry}  stop {thesis.risk.stop}  "
                  f"targets {thesis.risk.targets}  R:R {thesis.risk.rr_at_targets}")
            for r in thesis.risk.reasons:
                print("     " + r)
            order = execu.place(sym, thesis.risk, account)
            print(f"   ── EXECUTION (dry-run) ──")
            print(f"   size {order['size']} | risk {order['risk_pct']}% equity "
                  f"| {order['blocked']}")
        print()


if __name__ == "__main__":
    # a representative slice; pass config.INSTRUMENTS for the full set
    run(["EURUSD", "USDJPY", "XAUUSD", "BTCUSD", "WTIUSD"])
