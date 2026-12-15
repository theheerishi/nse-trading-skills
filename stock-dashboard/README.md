# NSE stock planner

A beginner-friendly dashboard for any NSE stock, built to be read at a glance:

- **📈 Stock**: a 🟢 Buy zone / 🟠 Wait / 🔴 Avoid verdict with a signal gauge and short reason chips; buy price, stop-loss, target and shares for your budget; a rupee "trade ladder" (loss at the stop, break-even, gain at the target after Groww charges); a chart with the buy zone and a scenario cone; odds from 1,000,000 simulated futures as a donut; momentum gauge, trend bars, company numbers and news, each with a one-line meaning.
- **🔎 Scanner**: the same verdict for a whole list (or 50 popular stocks) in one table, plus side-by-side compare.
- **📒 My trades**: a journal with live profit after charges and a stop-to-target meter per trade; CSV download/upload.
- **📚 Learn**: the terms in a line each.

Analysis only. It places no orders, and its odds are a model of what the stock's past volatility allows, not a forecast.

## Run it on your Mac

```bash
git clone https://github.com/theheerishi/nse-trading-skills.git
cd nse-trading-skills/stock-dashboard
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

It opens at http://localhost:8501. Type any NSE symbol (`BEL`, `KOTAKBANK`, `M&M`, `BAJAJ-AUTO`) in the sidebar, or add `.BO` for a BSE code. Switch on **Demo data** to try it with synthetic prices when you are offline.

## Host it free (Streamlit Community Cloud)

1. Sign in at https://share.streamlit.io with the GitHub account that owns this repo.
2. Click **Create app**, then **Deploy a public app from GitHub**.
3. Repository `theheerishi/nse-trading-skills`, branch `master`, main file path `stock-dashboard/app.py`.
4. Click **Deploy**. It reads `stock-dashboard/requirements.txt` and gives you a `*.streamlit.app` link.

Apps on the free tier are public by default; in the app's settings you can make it private and invite viewers by email. The app sleeps after a few days without visits and wakes on the next one. Yahoo sometimes rate-limits shared cloud servers, so if the hosted app says it couldn't load a symbol, wait a minute or run it locally.

## Where the numbers come from

| Part | Source |
| --- | --- |
| Daily prices (2 years, split-adjusted) | Yahoo Finance via `yfinance` |
| Fundamentals (P/E, P/B, ROE, margins…) | Yahoo Finance via `yfinance` |
| News | Yahoo Finance headlines for the ticker, plus Google News search for the company |
| Indicators, levels, plan, charges | Computed in `dashboard/analysis.py` |
| Scenarios | `dashboard/sim.py` (numpy, about 1 second for 1,000,000 paths) |

Yahoo's data is unofficial and can lag; check the price in Groww before you place an order.

## How the plan is built

- **Levels:** swing highs and lows (the extreme bar of 5 days either side) over the last year, merged when within 1.5% of each other; the 52-week high counts as resistance.
- **Buy zone:** the nearest support below the price, up to half an ATR(14) above it.
- **Stop-loss:** half an ATR under support, and never closer than one ATR to the entry (the repo's `stop-loss-strategies` skill).
- **Target:** the first resistance that pays at least twice the risk, otherwise a 2R measured target (`risk-reward-ratio`).
- **Size:** whole shares inside the budget, with the rupee risk at the stop (`position-sizing`).
- **Checklist:** trend (50/200-day averages), RSI below 70, MACD momentum, entry near today's price, reward at least 2x risk after charges, charges under a quarter of the reward.

## The simulation

Each scenario starts at the entry and replays random whole trading days (open, high, low and close, as moves from the previous close) from the stock's last year. It exits at the stop if a day's low reaches it, at the target if a day's high reaches it (the stop is checked first when a day touches both), at the open if the price gaps through either, or at the close of the last day. Profit and loss is after Groww charges.

By default the stock's average daily move is removed ("no edge"), so only its volatility drives the outcomes and the average result is roughly minus the charges unless the plan's levels favour it. "Past trend continues" keeps the average move, which flatters stocks that rose in the last year. Results days, news, sector moves and crashes larger than the last year held are not in the model.

## Groww charges used (delivery / CNC)

Brokerage 0.1% per order, at least ₹5 and at most ₹20; STT 0.1% on buy and sell; NSE transaction charge 0.00297%; SEBI ₹10 per crore; stamp duty 0.015% on the buy; DP charge ₹20 + GST per sell; GST 18% on brokerage, exchange and DP charges. A ₹2,000 round trip costs about ₹40, close to 2%. The rates live in `CHARGES` in `dashboard/analysis.py`.

## Tests

```bash
python -m unittest discover -s tests -v
```

## What came over from the day-trader skill pack

The `day-trader` pack (Alpaca/IBKR, US stocks) was the model for this dashboard. What carried over to NSE and Groww:

| Day-trader skill | Here |
| --- | --- |
| trader-exit (stop and target before entry) | Buy plan: ATR and structure stop, resistance or 2R target |
| trader-budget (size to budget and max loss) | Whole shares inside the budget, rupee risk shown |
| trader-risk (stop required, loss limit) | Checklist: reward at least 2x risk after charges |
| trader-timemachine (10,000 simulated sessions) | 1,000,000-scenario bootstrap on daily bars |
| trader-news (headlines per ticker) | Yahoo + Google News for the company |
| trader-analyst (reported numbers) | Fundamentals from Yahoo instead of SEC EDGAR |

What did not: **trader-scanner** (reads US symbol lists from Nasdaq), **trader-entry** (opening-range breakout on US 1-minute bars), **trader-pelosi** (US Congress trades) and **trader-broker** (sends orders to Alpaca or IBKR). Placing orders on Groww needs its paid Trade API, your own keys and a registered static IP, so this app stays analysis-only.
