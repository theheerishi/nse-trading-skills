"""Indicators, support/resistance, buy plan and Groww charges.

Pure functions on plain lists so they are easy to test. Candles are dicts
with keys date, open, high, low, close, volume, oldest first.

The rules follow the repo's skills:
- stop-loss-strategies: structure stop below support with an ATR buffer,
  never closer than 1x ATR(14) to the entry.
- risk-reward-ratio: take a setup only if the target pays at least 2x the risk.
- position-sizing: whole shares inside the budget; risk shown in rupees.
"""

from __future__ import annotations

import math

# --------------------------------------------------------------------------
# Groww delivery (CNC) charges. Checked against groww.in/pricing Dec 2026.
# Exchange/SEBI/stamp are the statutory NSE rates. Edit here if they change.
# --------------------------------------------------------------------------
CHARGES = {
    "brokerage_pct": 0.001,      # 0.1% per order ...
    "brokerage_min": 5.0,        # ... but at least Rs 5
    "brokerage_max": 20.0,       # ... and at most Rs 20
    "stt_pct": 0.001,            # 0.1% on buy and on sell (delivery)
    "exchange_pct": 0.0000297,   # NSE transaction charge 0.00297%
    "sebi_pct": 0.000001,        # Rs 10 per crore
    "stamp_buy_pct": 0.00015,    # 0.015% on buy only
    "gst_pct": 0.18,             # on brokerage + exchange + SEBI (+ DP)
    "dp_sell": 20.0,             # DP charge per scrip per sell day, + GST
}


def charges(buy_value: float, sell_value: float, c: dict = CHARGES) -> dict:
    """Round-trip delivery charges in rupees for one buy and one sell order."""

    def brokerage(v):
        return min(c["brokerage_max"], max(c["brokerage_min"], v * c["brokerage_pct"])) if v > 0 else 0.0

    b_buy, b_sell = brokerage(buy_value), brokerage(sell_value)
    stt = (buy_value + sell_value) * c["stt_pct"]
    exch = (buy_value + sell_value) * c["exchange_pct"]
    sebi = (buy_value + sell_value) * c["sebi_pct"]
    stamp = buy_value * c["stamp_buy_pct"]
    dp = c["dp_sell"] if sell_value > 0 else 0.0
    gst = (b_buy + b_sell + exch + sebi + dp) * c["gst_pct"]
    parts = {
        "Brokerage (buy + sell)": b_buy + b_sell,
        "STT": stt,
        "Exchange charges": exch,
        "SEBI fee": sebi,
        "Stamp duty": stamp,
        "DP charge (sell)": dp,
        "GST 18%": gst,
    }
    return {"parts": {k: round(v, 2) for k, v in parts.items()}, "total": round(sum(parts.values()), 2)}


# ------------------------------- indicators --------------------------------

def sma(values, n):
    out, s = [None] * len(values), 0.0
    for i, v in enumerate(values):
        s += v
        if i >= n:
            s -= values[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(values, n):
    out, k, prev = [None] * len(values), 2 / (n + 1), None
    for i, v in enumerate(values):
        if i < n - 1:
            continue
        prev = sum(values[: n]) / n if prev is None else v * k + prev * (1 - k)
        out[i] = prev
    return out


def rsi(closes, n=14):
    out = [None] * len(closes)
    if len(closes) <= n:
        return out
    gains = [max(closes[i] - closes[i - 1], 0) for i in range(1, len(closes))]
    losses = [max(closes[i - 1] - closes[i], 0) for i in range(1, len(closes))]
    ag, al = sum(gains[:n]) / n, sum(losses[:n]) / n
    for i in range(n, len(closes)):
        if i > n:
            ag = (ag * (n - 1) + gains[i - 1]) / n
            al = (al * (n - 1) + losses[i - 1]) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def atr(candles, n=14):
    out = [None] * len(candles)
    trs = []
    for i, c in enumerate(candles):
        pc = candles[i - 1]["close"] if i else c["close"]
        trs.append(max(c["high"] - c["low"], abs(c["high"] - pc), abs(c["low"] - pc)))
    if len(trs) <= n:
        return out
    a = sum(trs[1 : n + 1]) / n
    out[n] = a
    for i in range(n + 1, len(trs)):
        a = (a * (n - 1) + trs[i]) / n
        out[i] = a
    return out


def macd(closes, fast=12, slow=26, signal=9):
    ef, es = ema(closes, fast), ema(closes, slow)
    line = [f - s if f is not None and s is not None else None for f, s in zip(ef, es)]
    start = next((i for i, v in enumerate(line) if v is not None), None)
    sig = [None] * len(line)
    if start is not None:
        sub = ema(line[start:], signal)
        sig[start:] = sub
    hist = [l - s if l is not None and s is not None else None for l, s in zip(line, sig)]
    return line, sig, hist


# ------------------------------- levels ------------------------------------

def swing_points(candles, window=5, lookback=250):
    """Pivot highs/lows: the extreme bar of a +-window neighbourhood."""
    start = max(0, len(candles) - lookback)
    highs, lows = [], []
    for i in range(start + window, len(candles) - window):
        seg = candles[i - window : i + window + 1]
        if candles[i]["high"] == max(c["high"] for c in seg):
            highs.append((i, candles[i]["high"]))
        if candles[i]["low"] == min(c["low"] for c in seg):
            lows.append((i, candles[i]["low"]))
    return highs, lows


def cluster_levels(points, tol_pct=0.015):
    """Merge pivots within tol_pct of each other into one level with a touch count."""
    levels = []
    for _, price in sorted(points, key=lambda p: p[1]):
        if levels and abs(price - levels[-1]["price"]) / levels[-1]["price"] <= tol_pct:
            lv = levels[-1]
            lv["touches"] += 1
            lv["price"] += (price - lv["price"]) / lv["touches"]
        else:
            levels.append({"price": price, "touches": 1})
    for lv in levels:
        lv["price"] = round(lv["price"], 2)
    return levels


def support_resistance(candles, price):
    highs, lows = swing_points(candles)
    levels = cluster_levels(highs + lows)
    supports = sorted([l for l in levels if l["price"] < price], key=lambda l: -l["price"])
    resistances = sorted([l for l in levels if l["price"] > price], key=lambda l: l["price"])
    year = candles[-250:]
    hi52 = max(c["high"] for c in year)
    if hi52 > price and not any(abs(r["price"] - hi52) / hi52 < 0.015 for r in resistances):
        resistances.append({"price": round(hi52, 2), "touches": 1, "note": "52-week high"})
        resistances.sort(key=lambda l: l["price"])
    return supports[:5], resistances[:5]


# ------------------------------- the plan ----------------------------------

def _last(series):
    return next((v for v in reversed(series) if v is not None), None)


def build_plan(candles, price, budget=2000.0, min_rr=2.0):
    closes = [c["close"] for c in candles]
    a = _last(atr(candles)) or price * 0.02
    s20, s50, s200 = _last(sma(closes, 20)), _last(sma(closes, 50)), _last(sma(closes, 200))
    r = _last(rsi(closes))
    _, _, hist = macd(closes)
    supports, resistances = support_resistance(candles, price)

    notes = []
    if supports:
        support = supports[0]["price"]
        basis = f"nearest swing-low support ({supports[0]['touches']} touch{'es' if supports[0]['touches'] > 1 else ''})"
    else:
        support = round(price - 2 * a, 2)
        basis = "no swing low below price in a year, so 2x ATR under price"
        notes.append("Price is at or near its 1-year low: there is no tested support below.")

    zone_lo, zone_hi = support, support + 0.5 * a
    if zone_lo <= price <= zone_hi:
        entry = price
    else:
        entry = support + 0.25 * a
    stop = min(support - 0.5 * a, entry - 1.0 * a)
    risk = entry - stop

    target, target_basis = None, ""
    for lv in resistances:
        if lv["price"] > entry and (lv["price"] - entry) >= min_rr * risk:
            target, target_basis = lv["price"], lv.get("note") or f"resistance ({lv['touches']} touch{'es' if lv['touches'] > 1 else ''})"
            break
    first_hurdle = next((lv["price"] for lv in resistances if lv["price"] > entry), None)
    if target is None:
        target = entry + min_rr * risk
        target_basis = "measured 2R (no resistance far enough above)"
        if first_hurdle and first_hurdle < target:
            notes.append(f"Resistance at {first_hurdle:.2f} sits before the 2R target and may cap the move.")

    qty = int(budget // entry) if entry > 0 else 0
    if qty == 0:
        notes.append(f"One share costs more than the Rs {budget:,.0f} budget.")
    fee = charges(entry * qty, target * qty) if qty else {"total": 0.0, "parts": {}}
    fee_stop = charges(entry * qty, stop * qty) if qty else {"total": 0.0, "parts": {}}
    reward_rs = (target - entry) * qty - fee["total"]
    risk_rs = (entry - stop) * qty + fee_stop["total"]
    breakeven = entry + (fee["total"] / qty if qty else 0)

    checks = [
        {"label": "Uptrend: price above 50-day and 50-day above 200-day average",
         "ok": bool(s50 and s200 and price > s50 > s200)},
        {"label": "RSI(14) not overbought (below 70)", "ok": r is not None and r < 70},
        {"label": "MACD histogram positive (momentum turning up)", "ok": _last(hist) is not None and _last(hist) > 0},
        {"label": "Entry within 3% of today's price (could fill soon)", "ok": abs(price - entry) / price <= 0.03},
        {"label": f"Reward at least {min_rr:g}x risk after charges", "ok": qty > 0 and reward_rs >= min_rr * risk_rs},
        {"label": "Charges under 25% of the reward", "ok": qty > 0 and fee["total"] < 0.25 * max(reward_rs + fee["total"], 1e-9)},
    ]
    return {
        "atr": round(a, 2),
        "support": round(support, 2), "support_basis": basis,
        "zone": [round(zone_lo, 2), round(zone_hi, 2)],
        "entry": round(entry, 2), "stop": round(stop, 2),
        "target": round(target, 2), "target_basis": target_basis,
        "first_hurdle": first_hurdle,
        "rr": round((target - entry) / risk, 2) if risk > 0 else None,
        "qty": qty, "budget": budget, "capital_used": round(entry * qty, 2),
        "risk_rs": round(risk_rs, 2), "reward_rs": round(reward_rs, 2),
        "breakeven": round(breakeven, 2),
        "charges_at_target": fee, "charges_at_stop": fee_stop,
        "checks": checks, "notes": notes,
        "supports": supports, "resistances": resistances,
    }


def indicator_snapshot(candles):
    closes = [c["close"] for c in candles]
    vols = [c.get("volume") or 0 for c in candles]
    line, sig, hist = macd(closes)
    year = candles[-250:]
    v20 = _last(sma(vols, 20))
    snap = {
        "sma20": _last(sma(closes, 20)), "sma50": _last(sma(closes, 50)), "sma200": _last(sma(closes, 200)),
        "ema20": _last(ema(closes, 20)), "rsi14": _last(rsi(closes)), "atr14": _last(atr(candles)),
        "macd": _last(line), "macd_signal": _last(sig), "macd_hist": _last(hist),
        "high52": max(c["high"] for c in year), "low52": min(c["low"] for c in year),
        "volume_vs_20d": (vols[-1] / v20) if v20 else None,
        "ret_1m": closes[-1] / closes[-22] - 1 if len(closes) > 22 else None,
        "ret_3m": closes[-1] / closes[-64] - 1 if len(closes) > 64 else None,
        "ret_1y": closes[-1] / closes[-250] - 1 if len(closes) > 250 else None,
    }
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in snap.items()}


def series_for_chart(candles):
    closes = [c["close"] for c in candles]
    s50, s200 = sma(closes, 50), sma(closes, 200)
    return [
        {**c, "sma50": None if s50[i] is None else round(s50[i], 2), "sma200": None if s200[i] is None else round(s200[i], 2)}
        for i, c in enumerate(candles)
    ]


def day_moves(candles, lookback=250):
    """Each past day's open/high/low/close as log moves from the previous close.

    The simulation replays these whole days in random order (a bootstrap), so
    gaps, wide-range days and fat tails come from the stock's own history.
    """
    out = []
    start = max(1, len(candles) - lookback)
    for i in range(start, len(candles)):
        pc = candles[i - 1]["close"]
        c = candles[i]
        if min(pc, c["open"], c["high"], c["low"], c["close"]) <= 0:
            continue
        out.append([round(math.log(c[k] / pc), 6) for k in ("open", "high", "low", "close")])
    return out


def analyse(candles, price=None, budget=2000.0):
    if len(candles) < 60:
        raise ValueError("Need at least 60 daily candles to analyse this stock.")
    price = price or candles[-1]["close"]
    return {
        "price": price,
        "indicators": indicator_snapshot(candles),
        "plan": build_plan(candles, price, budget),
        "series": series_for_chart(candles[-260:]),
        "moves": day_moves(candles),
        "charges_config": CHARGES,
    }
