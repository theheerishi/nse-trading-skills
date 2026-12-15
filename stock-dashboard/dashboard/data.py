"""Market data for any NSE (or BSE) symbol, from free sources.

- Prices and fundamentals: Yahoo Finance through the `yfinance` package
  (NSE symbols end in .NS, BSE in .BO). Prices are split-adjusted.
- News: Yahoo Finance headlines for the ticker plus Google News search
  results for the company, newest first.

Yahoo's data is unofficial and can lag or have gaps; check prices against
Groww before you place an order.
"""

from __future__ import annotations

import email.utils
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9&\-]{0,19}(\.(NS|BO))?$")


def normalise_symbol(raw: str) -> str:
    s = (raw or "").strip().upper().replace(" ", "")
    if s.startswith("NSE:"):
        s = s[4:]
    if not SYMBOL_RE.match(s):
        raise ValueError(f"'{raw}' doesn't look like an NSE symbol (for example BEL, KOTAKBANK, M&M).")
    return s if s.endswith((".NS", ".BO")) else s + ".NS"


def _num(v):
    try:
        f = float(v)
        return None if f != f else f  # drop NaN
    except (TypeError, ValueError):
        return None


def fetch_candles(yahoo_symbol: str, period: str = "2y"):
    import yfinance as yf

    df = yf.Ticker(yahoo_symbol).history(period=period, interval="1d", auto_adjust=False, actions=False)
    if df is None or df.empty:
        raise LookupError(f"No price history found for {yahoo_symbol}. Check the symbol on NSE.")
    rows = []
    for ts, r in df.iterrows():
        o, h, l, c = (_num(r[k]) for k in ("Open", "High", "Low", "Close"))
        if None in (o, h, l, c) or c <= 0:
            continue
        rows.append({"date": ts.strftime("%Y-%m-%d"), "open": round(o, 2), "high": round(h, 2),
                     "low": round(l, 2), "close": round(c, 2), "volume": int(_num(r.get("Volume")) or 0)})
    return rows


def fetch_intraday(yahoo_symbol: str):
    """Today's 1-minute prices from Yahoo (delayed a few minutes for NSE)."""
    import yfinance as yf

    df = yf.Ticker(yahoo_symbol).history(period="1d", interval="1m", auto_adjust=False, actions=False)
    if df is None or df.empty:
        return None
    pts = []
    for ts, r in df.iterrows():
        c = _num(r["Close"])
        if c:
            pts.append({"t": ts.strftime("%H:%M"), "price": round(c, 2)})
    if not pts:
        return None
    return {"points": pts, "last": pts[-1]["price"], "time": pts[-1]["t"],
            "open": round(_num(df["Open"].iloc[0]) or pts[0]["price"], 2),
            "high": round(float(df["High"].max()), 2), "low": round(float(df["Low"].min()), 2),
            "date": df.index[-1].strftime("%Y-%m-%d")}


def demo_intraday(last_close: float, seed: int):
    """Synthetic minute prices that move a little on every call (for testing live mode)."""
    import random
    import time as _t

    n = 30 + int(_t.time() // 15) % 300
    rnd = random.Random(seed)
    p, pts = last_close, []
    for i in range(n):
        p *= 1 + rnd.gauss(0, 0.0012)
        pts.append({"t": f"{9 + (15 + i) // 60:02d}:{(15 + i) % 60:02d}", "price": round(p, 2)})
    prices = [x["price"] for x in pts]
    return {"points": pts, "last": prices[-1], "time": pts[-1]["t"], "open": prices[0],
            "high": max(prices), "low": min(prices), "date": "demo"}


FUNDAMENTAL_FIELDS = [
    ("Market cap", "marketCap", "crore"),
    ("P/E (trailing)", "trailingPE", "x"),
    ("P/E (forward)", "forwardPE", "x"),
    ("Price / book", "priceToBook", "x"),
    ("EPS (trailing)", "trailingEps", "rs"),
    ("Book value / share", "bookValue", "rs"),
    ("Return on equity", "returnOnEquity", "pct"),
    ("Return on assets", "returnOnAssets", "pct"),
    ("Profit margin", "profitMargins", "pct"),
    ("Revenue growth (yoy)", "revenueGrowth", "pct"),
    ("Earnings growth (yoy)", "earningsGrowth", "pct"),
    ("Debt / equity", "debtToEquity", "x"),
    ("Dividend yield", "dividendYield", "pct_raw"),
    ("Beta", "beta", "x"),
]


def fetch_profile(yahoo_symbol: str):
    import yfinance as yf

    t = yf.Ticker(yahoo_symbol)
    try:
        info = t.info or {}
    except Exception:  # Yahoo sometimes refuses the info call; prices still work
        info = {}
    fund = []
    for label, key, kind in FUNDAMENTAL_FIELDS:
        v = _num(info.get(key))
        if v is None:
            continue
        if kind == "crore":
            text = f"Rs {v / 1e7:,.0f} Cr"
        elif kind == "pct":
            text = f"{v * 100:.1f}%"
        elif kind == "pct_raw":  # yfinance already gives dividendYield in percent
            text = f"{v:.2f}%"
        elif kind == "rs":
            text = f"Rs {v:,.2f}"
        else:
            text = f"{v:,.2f}"
        fund.append({"metric": label, "value": text})
    live = None
    try:
        live = _num(t.fast_info["last_price"])
    except Exception:
        pass
    return {
        "name": info.get("longName") or info.get("shortName") or yahoo_symbol,
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "live_price": live,
        "fundamentals": fund,
    }


def _yahoo_news(yahoo_symbol: str, count: int = 8):
    import yfinance as yf

    out = []
    try:
        items = yf.Ticker(yahoo_symbol).get_news(count=count)
    except Exception:
        return out
    for it in items or []:
        c = it.get("content", it)
        url = ((c.get("canonicalUrl") or {}).get("url")) or c.get("link")
        date = c.get("pubDate") or c.get("providerPublishTime")
        if isinstance(date, (int, float)):
            date = datetime.fromtimestamp(date, tz=timezone.utc).isoformat()
        out.append({"title": c.get("title"), "url": url, "date": date,
                    "source": (c.get("provider") or {}).get("displayName") or c.get("publisher") or "Yahoo Finance"})
    return out


def _google_news(query: str, count: int = 10):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    try:
        import requests  # ships its own CA bundle; urllib fails HTTPS on some macOS Pythons

        r = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0 (stock-dashboard)"})
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception:
        return []
    out = []
    for item in root.iter("item"):
        title = item.findtext("title") or ""
        src = item.findtext("source") or ""
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        date = item.findtext("pubDate")
        try:
            date = email.utils.parsedate_to_datetime(date).isoformat()
        except Exception:
            pass
        out.append({"title": title, "url": item.findtext("link"), "date": date, "source": src or "Google News"})
        if len(out) >= count:
            break
    return out


_SUFFIXES = {"ltd", "limited", "inc", "plc"}


_SHARED_FIRST_WORDS = {
    "tata", "adani", "bajaj", "hdfc", "icici", "aditya", "godrej", "jindal", "bharat", "indian", "india",
    "state", "union", "central", "national", "hindustan", "punjab", "bank", "power", "gujarat", "mahindra",
    "larsen", "reliance", "birla", "shriram", "muthoot", "oil", "coal", "steel", "life", "general", "new",
    "great", "jsw", "sun", "max", "home", "first", "the", "united", "global", "asian", "eastern", "southern",
}


def news_keywords(yahoo_symbol: str, company: str):
    """Phrases a headline must contain to count as news about this stock:
    the NSE symbol, the company name without "Ltd", and for long names its
    first two words ("Kotak Mahindra" for Kotak Mahindra Bank)."""
    words = [w for w in re.findall(r"[a-z0-9&]+", (company or "").lower()) if w not in _SUFFIXES]
    keys = {yahoo_symbol.split(".")[0].lower()}
    if words:
        keys.add(" ".join(words))
    if len(words) >= 3:
        keys.add(" ".join(words[:2]))
    # A distinctive first word on its own ("kotak"), but not group or generic names
    # that many companies share ("tata", "bank", "indian").
    if len(words) >= 2 and len(words[0]) >= 4 and words[0] not in _SHARED_FIRST_WORDS:
        keys.add(words[0])
    return keys


def is_about(title: str, keys) -> bool:
    t = " " + re.sub(r"[^a-z0-9& ]+", " ", (title or "").lower()) + " "
    return any(f" {k} " in t for k in keys)


def fetch_news(yahoo_symbol: str, company: str, count: int = 12):
    seen, merged = set(), []
    keys = news_keywords(yahoo_symbol, company)
    for n in _yahoo_news(yahoo_symbol) + _google_news(f'"{company}" share OR stock', count):
        key = (n.get("title") or "").lower()[:80]
        if not n.get("title") or key in seen or not str(n.get("url", "")).startswith("http"):
            continue
        if not is_about(n["title"], keys):
            continue
        seen.add(key)
        merged.append(n)
    merged.sort(key=lambda n: str(n.get("date") or ""), reverse=True)
    return merged[:count]


def demo_candles(seed: int = 1, n: int = 500, start: float = 150.0):
    """Synthetic candles for trying the app offline (`--demo`). Not real prices."""
    import random

    rnd = random.Random(seed)
    rows, p = [], start
    d = datetime(2025, 1, 1)
    from datetime import timedelta

    while len(rows) < n:
        d += timedelta(days=1)
        if d.weekday() >= 5:
            continue
        o = p * (1 + rnd.gauss(0, 0.006))
        c = o * (1 + rnd.gauss(0.0004, 0.016))
        h = max(o, c) * (1 + abs(rnd.gauss(0, 0.007)))
        l = min(o, c) * (1 - abs(rnd.gauss(0, 0.007)))
        rows.append({"date": d.strftime("%Y-%m-%d"), "open": round(o, 2), "high": round(h, 2),
                     "low": round(l, 2), "close": round(c, 2), "volume": int(rnd.uniform(2e6, 9e6))})
        p = c
    return rows


def _frame_to_rows(df):
    rows = []
    for ts, r in df.iterrows():
        o, h, l, c = (_num(r.get(k)) for k in ("Open", "High", "Low", "Close"))
        if None in (o, h, l, c) or c <= 0:
            continue
        rows.append({"date": ts.strftime("%Y-%m-%d"), "open": round(o, 2), "high": round(h, 2),
                     "low": round(l, 2), "close": round(c, 2), "volume": int(_num(r.get("Volume")) or 0)})
    return rows


def fetch_many(yahoo_symbols, period: str = "2y"):
    """Daily candles for many symbols in one Yahoo request: {symbol: rows}."""
    import yfinance as yf

    syms = list(dict.fromkeys(yahoo_symbols))
    if not syms:
        return {}
    df = yf.download(syms, period=period, interval="1d", auto_adjust=False, actions=False,
                     group_by="ticker", threads=True, progress=False)
    out = {}
    for s in syms:
        try:
            sub = df[s] if len(syms) > 1 else df
            if hasattr(sub.columns, "levels"):  # single ticker can still come back multi-indexed
                sub = sub.droplevel(0, axis=1) if sub.columns.nlevels > 1 else sub
            rows = _frame_to_rows(sub.dropna(how="all"))
        except Exception:
            rows = []
        out[s] = rows
    return out


# A starting list for the scanner: large, liquid NSE stocks across sectors.
# Not an index's official constituent list; edit it to taste in the app.
POPULAR = [
    "RELIANCE", "HDFCBANK", "ICICIBANK", "INFY", "TCS", "SBIN", "BHARTIARTL", "ITC", "LT", "KOTAKBANK",
    "AXISBANK", "HINDUNILVR", "BAJFINANCE", "MARUTI", "SUNPHARMA", "TITAN", "ULTRACEMCO", "NTPC",
    "POWERGRID", "TATASTEEL", "M&M", "ONGC", "COALINDIA", "BEL", "HAL", "WIPRO", "HCLTECH", "ADANIPORTS",
    "BANKBARODA", "BANKINDIA", "PNB", "CANBK", "IOC", "BPCL", "GAIL", "TATAPOWER", "VEDL", "JSWSTEEL",
    "HINDALCO", "DRREDDY", "CIPLA", "ASIANPAINT", "NESTLEIND", "TECHM", "IRFC", "RECLTD", "PFC", "NHPC",
    "IDFCFIRSTB", "YESBANK",
]
