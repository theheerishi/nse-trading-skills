"""Plain-language verdicts and explanations for beginners.

Everything here turns numbers into short sentences. The verdict is a rule
of thumb built from the repo's skills (trend, momentum, risk-reward after
charges), not a recommendation.
"""

from __future__ import annotations

from . import analysis

BUY, WAIT, AVOID = "Buy zone", "Wait", "Avoid for now"


def _rs(v):
    return f"₹{v:,.2f}"


def verdict(price: float, ind: dict, plan: dict, budget: float) -> dict:
    """Return {label, tone, headline, reasons, next_step}.

    tone is "green", "orange" or "red" for the badge colour.
    """
    entry, stop, target, qty = plan["entry"], plan["stop"], plan["target"], plan["qty"]
    s50, s200, rsi = ind.get("sma50"), ind.get("sma200"), ind.get("rsi14")
    up = bool(s50 and s200 and price > s50 > s200)
    down = bool(s50 and s200 and price < s200 and s50 < s200)
    gap = (price - entry) / price if price else 0  # how far above the buy zone we are

    net_reward = net_risk = None
    if qty:
        net_reward = (target - entry) * qty - analysis.charges(entry * qty, target * qty)["total"]
        net_risk = (entry - stop) * qty + analysis.charges(entry * qty, stop * qty)["total"]
    rr_net = (net_reward / net_risk) if net_risk else None

    good, bad = [], []
    if up:
        good.append("Uptrend")
    elif down:
        bad.append("Downtrend")
    else:
        bad.append("No clear trend")
    if rsi is not None:
        if rsi >= 70:
            bad.append(f"Overheated (RSI {rsi:.0f})")
        elif rsi <= 30:
            bad.append(f"Falling hard (RSI {rsi:.0f})")
        else:
            good.append(f"Calm momentum (RSI {rsi:.0f})")
    if abs(gap) <= 0.02:
        good.append("At the buy zone")
    else:
        bad.append(f"{gap * 100:.0f}% above buy zone" if gap > 0 else "Below the buy zone")
    if rr_net is not None:
        if rr_net >= 2:
            good.append(f"Win {rr_net:.1f}x the risk")
        else:
            bad.append(f"Win only {rr_net:.1f}x the risk")
    checks_total = len(good) + len(bad)

    if qty == 0:
        return {"label": AVOID, "tone": "red",
                "headline": f"One share costs more than ₹{budget:,.0f}.",
                "reasons": good + bad, "good": good, "bad": bad, "score": len(good), "out_of": checks_total,
                "next_step": "Raise the budget or pick a cheaper stock."}

    zone_lo, zone_hi = plan["zone"]
    if down:
        label, tone = AVOID, "red"
        headline = "It's in a downtrend."
        step = "Check again once it is back above its 200-day average."
    elif rr_net is not None and rr_net < 1:
        label, tone = AVOID, "red"
        headline = "After charges, the gain at the target is smaller than the loss at the stop."
        step = "Not worth it at this size. A larger amount per trade shrinks the charges' share."
    elif up and abs(gap) <= 0.02 and (rsi is None or rsi < 70) and rr_net is not None and rr_net >= 2:
        label, tone = BUY, "green"
        headline = f"Price is in the buy zone ({_rs(zone_lo)}–{_rs(zone_hi)})."
        step = f"Buy {qty}, stop-loss {_rs(stop)}, target {_rs(target)}."
    else:
        label, tone = WAIT, "orange"
        if gap > 0.02:
            headline = f"Wait for a dip to {_rs(zone_lo)}–{_rs(zone_hi)}."
            step = f"Limit buy at {_rs(entry)}, stop-loss {_rs(stop)}."
        else:
            headline = "Not enough signals line up yet."
            step = "Watch it for a few days."
    return {"label": label, "tone": tone, "headline": headline, "reasons": good + bad,
            "good": good, "bad": bad, "score": len(good), "out_of": checks_total, "next_step": step}


def indicator_rows(price: float, ind: dict) -> list[dict]:
    """Rows of (What, Value, What it means) for the indicators table."""
    rows = []

    def add(name, value, meaning):
        rows.append({"What": name, "Value": value, "What it means": meaning})

    for key, label, days in (("sma20", "20-day average price", 20), ("sma50", "50-day average price", 50),
                             ("sma200", "200-day average price", 200)):
        v = ind.get(key)
        if v:
            side = "above" if price > v else "below"
            add(label, _rs(v), f"Today's price is {abs(price / v - 1) * 100:.1f}% {side} the average of the last {days} days."
                + (" Long-term investors watch this line most." if days == 200 else ""))
    r = ind.get("rsi14")
    if r is not None:
        mood = ("overheated: it rose fast and often cools off" if r >= 70 else
                "oversold: it fell fast and may bounce" if r <= 30 else
                "normal" if 40 <= r <= 60 else "leaning strong" if r > 60 else "leaning weak")
        add("RSI (momentum, 0 to 100)", f"{r:.0f}", f"Momentum is {mood}. Above 70 is overheated, below 30 is oversold.")
    h = ind.get("macd_hist")
    if h is not None:
        add("MACD (trend momentum)", f"{h:+.2f}",
            "Positive: short-term momentum is pointing up." if h > 0 else "Negative: short-term momentum is pointing down.")
    a = ind.get("atr14")
    if a:
        add("Typical daily move (ATR)", _rs(a), f"On an average day the price swings about {a / price * 100:.1f}%. "
            "Stops closer than this get hit by normal noise.")
    v = ind.get("volume_vs_20d")
    if v:
        add("Today's volume vs normal", f"{v:.2f}x",
            "Busier than usual: a move today carries more weight." if v > 1.3 else
            "Quieter than usual." if v < 0.7 else "About a normal day.")
    return rows


GLOSSARY = [
    ("Support", "A price where the stock stopped falling and bounced before. Buyers tend to step in there again."),
    ("Resistance", "A price where the stock stopped rising before. Sellers tend to take profit there."),
    ("Buy zone", "The band just above the nearest support. Buying there keeps the stop-loss close, so the loss is small if you're wrong."),
    ("Stop-loss", "The price at which you sell to cap the loss. Set it in Groww as a stop-loss or GTT order right after buying."),
    ("Target", "The price at which you plan to take profit, usually the next resistance."),
    ("Reward : risk", "How much you'd make at the target for every ₹1 you'd lose at the stop. Aim for 2 or more after charges."),
    ("Moving average", "The average closing price over the last N days. Price above a rising 200-day average is an uptrend."),
    ("RSI", "Relative Strength Index, 0 to 100. It measures how fast the price moved recently. Over 70 is overheated, under 30 is oversold."),
    ("MACD", "Compares a fast and a slow average. Positive means short-term momentum is up."),
    ("ATR", "Average True Range: the size of a typical day's move in rupees."),
    ("P/E", "Price ÷ yearly earnings per share. How many years of today's profit you pay for. Compare with similar companies."),
    ("P/B", "Price ÷ book value per share. Banks are often judged on this."),
    ("ROE", "Return on equity: yearly profit as a % of shareholders' money. Above 15% is usually good."),
    ("Delivery (CNC)", "Buying shares to hold for days or weeks. Groww charges about ₹40 to buy and sell ₹2,000 worth."),
    ("Simulation", "We replay random real days from the stock's last year a million times to see how often the target or the stop is hit first. It's a model, not a forecast."),
    ("No edge", "The simulation removes the stock's average past rise or fall, so it only uses how much it moves. Under that assumption the average result is about minus the charges: an honest reminder that only a real edge pays."),
]
