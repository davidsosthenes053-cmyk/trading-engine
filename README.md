# Trading Engine (experimental)

> An experimental learning project. It is not used for live trading.

Python engine that analyses 14 forex pairs plus gold, silver, oil and Bitcoin, and turns market data into one clear trading plan per instrument: **BUY, SELL, HOLD or WAIT**, with the reasons behind it and a calculated stop-loss and take-profit.

## Overview

Manual trading decisions mix many signals (interest rates, inflation, trend, momentum, volume) and are easy to make on emotion. This engine applies the same rules every time: fundamentals decide the direction, technical analysis decides the timing, and if the two disagree it says WAIT.

## Features

- **Fundamentals (macro bias):** reads a table of central bank rates, inflation, GDP and unemployment per currency and scores each pair from -100 to +100.
- **Technical analysis:** trend (moving averages), momentum, ATR volatility and volume zones from price data.
- **Multi-timeframe filter:** only allows trades in the direction of the daily trend, using the 1-hour chart for timing.
- **Risk plan:** stop-loss at 1.5× ATR and take-profits at 2R and 3R, snapped to nearby volume levels where it makes sense.
- **Confluence decision:** combines fundamentals (60%) and technicals (40%) into one score and one decision, with the reasons listed.
- **Live view:** connects to a MetaTrader 5 terminal for real-time prices and locks each plan's entry, stop and target once a setup fires, tracking it as WAITING, READY or INVALID.
- **Backtester:** a walk-forward backtest of the technical and risk logic on historical prices, with no look-ahead.
- **Safety guardrails:** automated order execution is switched off by default, with a hard cap on risk per trade (0.5%) and a daily loss kill-switch (2%).

## Tech stack

| Area | Tools |
|---|---|
| Language | Python |
| Data | pandas, NumPy |
| Market data and execution | MetaTrader 5 (Windows) |

## Project structure

| File | Purpose |
|---|---|
| `config.py` | Instruments, weights, thresholds and risk limits |
| `table_fundamentals.py` | Manual table of macro data per currency |
| `fundamentals.py`, `macro.py` | Turn macro data into a directional bias |
| `technical.py`, `multitimeframe.py` | Trend, momentum, volume and daily-trend filter |
| `risk.py` | Stop-loss and take-profit calculation |
| `confluence.py` | Combines everything into one decision |
| `backtest.py` | Walk-forward backtest |
| `run_demo.py` | Full pipeline on sample data |
| `run_live.py`, `mt5_provider.py` | Live view from MetaTrader 5 |
| `execution.py` | Order execution (dry-run by default) |

## Getting started

### Prerequisites

- Python 3.10 or later
- MetaTrader 5 on Windows (only for the live view)

### Installation

1. Clone the repository and install dependencies:

   ```bash
   git clone https://github.com/davidsosthenes053-cmyk/trading-engine.git
   cd trading-engine
   pip install -r requirements.txt
   ```

2. Run the full pipeline on sample data (no trading account needed):

   ```bash
   python run_demo.py
   ```

## Future improvements

- Run large backtests and publish the results (win rate, average R, drawdown)
- Pull fundamentals automatically from a data API instead of a manual table
- A web dashboard showing live plans across all instruments
- Unit tests for the scoring and risk calculations

## Disclaimer

This is a personal research project. The signals are not proven profitable and nothing here is financial advice.

## Author

David Sosthenes Nyakia ([GitHub](https://github.com/davidsosthenes053-cmyk))
