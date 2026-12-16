"""
MANUAL FUNDAMENTALS TABLE  — the ONE file you maintain by hand.

Edit a number when a central bank moves or fresh data prints (rates ~1-2x/month
total across all banks; CPI/GDP/unemployment monthly/quarterly). The engine
reads these and does ALL the quant work: rate differentials + a growth/inflation/
labour lean per currency -> per-pair macro bias. You handle real-time news.

UNITS (keep consistent or the math lies):
  policy_rate  : policy rate, PERCENT        e.g. 4.50
  cpi          : headline YoY inflation, %   e.g. 3.0
  gdp          : latest YoY real GDP, %      e.g. 2.5
  unemployment : unemployment rate, %        e.g. 4.2
  nfp          : USD ONLY — last NFP, THOUSANDS  e.g. 175

==============================  WARNING  ==============================
The numbers below are ILLUSTRATIVE PLACEHOLDERS so the engine runs. They
are NOT current. Replace EVERY one with the real current figure before you
read anything into a signal. Ask me and I'll look up the live values.
======================================================================
"""

CURRENCY_DATA = {
    # current ~early June 2026 — RE-VERIFY before relying on a signal
    "USD": {"policy_rate": 3.75, "cpi": 4.2, "gdp": 2.7, "unemployment": 4.3, "nfp": 172},
    "EUR": {"policy_rate": 2.25, "cpi": 3.2, "gdp": 0.8, "unemployment": 6.3},
    "GBP": {"policy_rate": 3.75, "cpi": 2.8, "gdp": 1.3, "unemployment": 5.0},
    "JPY": {"policy_rate": 1.00, "cpi": 1.4, "gdp": 0.8, "unemployment": 2.5},
    "CHF": {"policy_rate": 0.00, "cpi": 0.3, "gdp": 1.0, "unemployment": 3.0},
    "AUD": {"policy_rate": 4.35, "cpi": 4.6, "gdp": 1.8, "unemployment": 4.5},
    "CAD": {"policy_rate": 2.25, "cpi": 2.8, "gdp": 1.2, "unemployment": 6.5},
    "NZD": {"policy_rate": 2.25, "cpi": 3.0, "gdp": 1.3, "unemployment": 5.2},
}