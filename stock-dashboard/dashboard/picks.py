"""Stock picks: scan many NSE stocks, backtest the plan rule on each, rank the ones
where the rule has made money after Groww charges *and* a setup is near now.

Honest by design: every pick shows how the same rule did on that stock over the past
year or so (trades, win rate, average profit after charges). Past results are not a
promise; a small number of trades means the number is noisy.
"""
from __future__ import annotations

import csv
import io
import requests

from .analysis import build_plan, charges, indicator_snapshot
from .explain import verdict

NIFTY500_URLS = [
    "https://niftyindices.com/IndexConstituent/ind_nifty500list.csv",
    "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv",
    "https://archives.nseindia.com/content/indices/ind_nifty500list.csv",
]

# Fallback universe (large, liquid NSE names) used when the Nifty 500 list can't be fetched.
FALLBACK_UNIVERSE = """
RELIANCE TCS HDFCBANK ICICIBANK INFY BHARTIARTL SBIN ITC HINDUNILVR LT KOTAKBANK AXISBANK
BAJFINANCE MARUTI SUNPHARMA HCLTECH M&M TITAN ULTRACEMCO NTPC ONGC POWERGRID TATASTEEL
ADANIENT ADANIPORTS ASIANPAINT WIPRO NESTLEIND JSWSTEEL COALINDIA BAJAJFINSV TECHM GRASIM
HINDALCO INDUSINDBK DRREDDY CIPLA BRITANNIA EICHERMOT HEROMOTOCO APOLLOHOSP TATACONSUM
DIVISLAB SBILIFE HDFCLIFE BPCL SHRIRAMFIN TRENT BEL HAL BANKBARODA PNB CANBK UNIONBANK
BANKINDIA IDFCFIRSTB FEDERALBNK AUBANK BANDHANBNK YESBANK IOB INDIANB IRFC RVNL IRCTC NHPC
SJVN NMDC SAIL GAIL IOC HINDPETRO OIL PETRONET TATAPOWER ADANIPOWER JSWENERGY TORNTPOWER
NLCINDIA RECLTD PFC IREDA HUDCO BHEL BEML COCHINSHIP MAZDOCK BDL SIEMENS ABB CGPOWER
HAVELLS POLYCAB KEI DIXON VOLTAS BLUESTARCO CROMPTON TMPV ASHOKLEY TVSMOTOR BAJAJ-AUTO
BOSCHLTD MOTHERSON BHARATFORG EXIDEIND ARE&M MRF APOLLOTYRE BALKRISIND CEATLTD
DLF GODREJPROP OBEROIRLTY PRESTIGE LODHA PHOENIXLTD AMBUJACEM ACC SHREECEM DALBHARAT
JKCEMENT RAMCOCEM PIDILITIND BERGEPAINT KANSAINER DABUR MARICO GODREJCP COLPAL EMAMILTD
UBL UNITDSPR RADICO VBL JUBLFOOD DMART NYKAA ETERNAL PAYTM POLICYBZR DELHIVERY
LUPIN AUROPHARMA BIOCON ZYDUSLIFE TORNTPHARM ALKEM GLENMARK IPCALAB LAURUSLABS GRANULES
MAXHEALTH FORTIS LALPATHLAB METROPOLIS MPHASIS PERSISTENT COFORGE LTTS KPITTECH
TATAELXSI OFSS TATACOMM IDEA INDUSTOWER HFCL TATACHEM UPL PIIND COROMANDEL CHAMBLFERT
DEEPAKNTR SRF AARTIIND NAVINFLUOR ATUL IGL MGL CONCOR BHARATFORG CUMMINSIND
THERMAX ESCORTS ASTRAL SUPREMEIND APLAPOLLO JINDALSTEL JSL NATIONALUM HINDZINC VEDL
HINDCOPPER MOIL LICHSGFIN MUTHOOTFIN MANAPPURAM CHOLAFIN M&MFIN BAJAJHLDNG SUNDARMFIN
POONAWALLA ABCAPITAL LICI GICRE NIACL ICICIPRULI ICICIGI SBICARD HDFCAMC NAUKRI INDHOTEL
EIHOTEL LEMONTREE PVRINOX SUNTV ZEEL IEX MCX CDSL BSE ANGELONE KFINTECH CAMS
PAGEIND RAYMOND ABFRL TRIDENT WELSPUNLIV KAJARIACER CENTURYPLY GRAPHITE HEG
""".split()


INDUSTRY: dict = {}  # symbol -> NSE industry, filled from the Nifty 500 list


def nse_universe(timeout: float = 8.0):
    """Nifty 500 symbols from NSE's public CSV; falls back to the built-in list."""
    for url in NIFTY500_URLS:
        try:
            # requests ships its own CA certificates (python.org builds on macOS often can't verify HTTPS with urllib)
            r = requests.get(url, timeout=timeout, headers={
                "User-Agent": "Mozilla/5.0 (Macintosh) AppleWebKit/537.36 Chrome/131 Safari/537.36", "Accept": "text/csv,*/*"})
            r.raise_for_status()
            text = r.content.decode("utf-8-sig", "replace")
            rows = [row for row in csv.DictReader(io.StringIO(text)) if row.get("Symbol")]
            syms = [row["Symbol"].strip() for row in rows]
            INDUSTRY.update({row["Symbol"].strip(): (row.get("Industry") or "").strip() for row in rows})
            if len(syms) > 100:
                return syms, f"Nifty 500 ({len(syms)} stocks, NSE list)"
        except Exception:
            continue
    seen, out = set(), []
    for s in FALLBACK_UNIVERSE:
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out, f"{len(out)} large NSE stocks (built-in list)"


def backtest(candles, budget=2000.0, lookback_days=250, step=3, fill_days=5, hold_days=20, warmup=200):
    """Replay the plan rule over the past `lookback_days` sessions.

    On each test day the plan is built from data up to that day only. A buy limit at the
    plan's entry fills if a low touches it within `fill_days`; then the trade exits at the
    stop, the target, or the close after `hold_days`. Gaps through a level exit at the open.
    One trade at a time. Profit is in rupees after Groww delivery charges.
    """
    n = len(candles)
    start = max(warmup, n - lookback_days)
    trades = []
    t = start
    while t < n - 1:
        hist = candles[: t + 1]
        price = hist[-1]["close"]
        try:
            plan = build_plan(hist, price, budget)
        except Exception:
            t += step
            continue
        entry, stop, target, qty = plan["entry"], plan["stop"], plan["target"], plan["qty"]
        if qty <= 0 or not (stop < entry < target) or (price - entry) / price > 0.05:
            t += step
            continue
        fill_t = None
        for k in range(t + 1, min(n, t + 1 + fill_days)):
            if candles[k]["low"] <= entry:
                fill_t = k
                break
        if fill_t is None:
            t += step
            continue
        # fill price: limit, or the open if it gapped below the limit
        fill = min(entry, candles[fill_t]["open"])
        exit_px, exit_t, why = None, None, "time"
        for k in range(fill_t, min(n, fill_t + hold_days)):
            c = candles[k]
            if c["low"] <= stop:
                exit_px = min(stop, c["open"]) if k > fill_t else stop
                exit_t, why = k, "stop"
                break
            if c["high"] >= target and k > fill_t:
                exit_px = max(target, c["open"])
                exit_t, why = k, "target"
                break
        if exit_px is None:
            exit_t = min(n - 1, fill_t + hold_days - 1)
            if exit_t == n - 1 and fill_t + hold_days - 1 > n - 1:
                break  # still open today; don't count
            exit_px = candles[exit_t]["close"]
        fee = charges(fill * qty, exit_px * qty)["total"]
        pnl = (exit_px - fill) * qty - fee
        trades.append({"buy_date": candles[fill_t]["date"], "sell_date": candles[exit_t]["date"],
                       "buy": round(fill, 2), "sell": round(exit_px, 2), "qty": qty,
                       "pnl": round(pnl, 2), "exit": why, "days": exit_t - fill_t + 1})
        t = exit_t + 1
    wins = [x for x in trades if x["pnl"] > 0]
    losses = [x for x in trades if x["pnl"] <= 0]
    gross_win = sum(x["pnl"] for x in wins)
    gross_loss = -sum(x["pnl"] for x in losses)
    total = sum(x["pnl"] for x in trades)
    return {
        "trades": trades, "n": len(trades),
        "win_rate": round(len(wins) / len(trades) * 100, 1) if trades else None,
        "total_pnl": round(total, 2),
        "avg_pnl": round(total / len(trades), 2) if trades else None,
        "profit_factor": round(gross_win / gross_loss, 2) if gross_loss > 0 else (None if not wins else 99.0),
        "targets": sum(1 for x in trades if x["exit"] == "target"),
        "stops": sum(1 for x in trades if x["exit"] == "stop"),
    }


def _pc(v):
    return None if v is None else round(v * 100, 2)


def evaluate(symbol, candles, budget=2000.0):
    """Today's plan + verdict + the rule's backtest on this stock."""
    price = candles[-1]["close"]
    plan = build_plan(candles, price, budget)
    ind = indicator_snapshot(candles)
    v = verdict(price, ind, plan, budget)
    bt = backtest(candles, budget)
    dist = (price - plan["entry"]) / price * 100
    # Confidence: shrink the average toward zero when there are few trades.
    n = bt["n"]
    edge = (bt["avg_pnl"] or 0.0) * n / (n + 5)
    score = edge + 3.0 * v["score"] - max(0.0, dist - 2.0) * 2.0
    if v["label"].startswith("Avoid"):
        score -= 50
    if plan["qty"] <= 0:
        score -= 100  # can't buy even one share with this budget
    return {
        "symbol": symbol, "price": round(price, 2), "verdict": v["label"], "tone": v["tone"],
        "signals": v["score"], "signals_of": v["out_of"], "reasons": v["good"], "warnings": v["bad"],
        "entry": plan["entry"], "stop": plan["stop"], "target": plan["target"], "qty": plan["qty"],
        "reward_rs": plan["reward_rs"], "risk_rs": plan["risk_rs"], "rr": plan["rr"],
        "dist_to_entry_pct": round(dist, 2),
        "bt_n": n, "bt_win_rate": bt["win_rate"], "bt_avg_pnl": bt["avg_pnl"],
        "bt_total_pnl": bt["total_pnl"], "bt_profit_factor": bt["profit_factor"],
        "bt_targets": bt["targets"], "bt_stops": bt["stops"],
        "ret_1m": _pc(ind.get("ret_1m")), "ret_3m": _pc(ind.get("ret_3m")), "rsi": ind.get("rsi14"),
        "score": round(score, 2),
        "spark": [round(c["close"], 2) for c in candles[-90:]],
        "equity": [round(sum(x["pnl"] for x in bt["trades"][:i + 1]), 2) for i in range(n)],
        "is_near": (n >= 4 and (bt["avg_pnl"] or 0) > 0 and plan["qty"] > 0 and dist <= 8.0),
        "is_pick": (n >= 4 and (bt["avg_pnl"] or 0) > 0 and (bt["profit_factor"] or 0) >= 1.2
                    and not v["label"].startswith("Avoid") and plan["qty"] > 0 and dist <= 5.0),
    }


def rank(results, top=10):
    picks = sorted((r for r in results if r["is_pick"]), key=lambda r: r["score"], reverse=True)
    return picks[:top]


def near_misses(results, top=6):
    """Stocks where the rule has made money but today's setup isn't ready yet."""
    rows = sorted((r for r in results if r.get("is_near") and not r["is_pick"]), key=lambda r: r["score"], reverse=True)
    return rows[:top]
