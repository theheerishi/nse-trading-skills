"""Data for the terminal views: market overview, company description, financials,
peers, events and news sentiment. Free sources only (Yahoo Finance via yfinance,
NSE's public Nifty 500 list, Google News RSS); every block says where it came
from and how delayed it is.
"""
from __future__ import annotations

import math
import re
from concurrent.futures import ThreadPoolExecutor

YAHOO = {"source": "Yahoo Finance", "delay": "~15 min delayed"}
YAHOO_EOD = {"source": "Yahoo Finance", "delay": "~15 min delayed in market hours; % changes vs previous close"}
YAHOO_FUND = {"source": "Yahoo Finance (company filings)", "delay": "quarterly"}

INDICES = [
    ("^NSEI", "NIFTY 50", "India"), ("^NSEBANK", "NIFTY BANK", "India"), ("^BSESN", "SENSEX", "India"),
    ("^NSEMDCP50", "NIFTY MIDCAP 50", "India"), ("^INDIAVIX", "INDIA VIX", "India"),
    ("^GSPC", "S&P 500", "World"), ("^IXIC", "NASDAQ", "World"), ("^FTSE", "FTSE 100", "World"),
    ("^N225", "NIKKEI 225", "World"), ("^HSI", "HANG SENG", "World"),
    ("INR=X", "USD/INR", "Macro"), ("BZ=F", "BRENT CRUDE", "Macro"), ("GC=F", "GOLD", "Macro"),
    ("^TNX", "US 10Y YIELD", "Macro"),
]
SECTORS = [
    ("^CNXIT", "IT"), ("NIFTY_FIN_SERVICE.NS", "FIN SERVICES"), ("^CNXAUTO", "AUTO"), ("^CNXPHARMA", "PHARMA"),
    ("^CNXFMCG", "FMCG"), ("^CNXMETAL", "METAL"), ("^CNXREALTY", "REALTY"), ("^CNXENERGY", "ENERGY"),
    ("^CNXPSUBANK", "PSU BANK"), ("^CNXMEDIA", "MEDIA"), ("^CNXINFRA", "INFRA"), ("^CNXPSE", "PSE"),
]
# Nifty 50 members by sector (for the heatmap and market breadth).
NIFTY50 = {
    "Financials": ["HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK", "BAJFINANCE", "BAJAJFINSV", "INDUSINDBK",
                   "SBILIFE", "HDFCLIFE", "SHRIRAMFIN", "JIOFIN"],
    "IT": ["TCS", "INFY", "HCLTECH", "WIPRO", "TECHM"],
    "Energy": ["RELIANCE", "ONGC", "NTPC", "POWERGRID", "COALINDIA", "BPCL", "ADANIENT"],
    "Consumer": ["ITC", "HINDUNILVR", "NESTLEIND", "TATACONSUM", "BRITANNIA", "TITAN", "ASIANPAINT", "TRENT", "ETERNAL"],
    "Auto": ["MARUTI", "M&M", "TMPV", "BAJAJ-AUTO", "EICHERMOT", "HEROMOTOCO"],
    "Industrials": ["LT", "BEL", "ADANIPORTS", "ULTRACEMCO", "GRASIM"],
    "Metals": ["TATASTEEL", "JSWSTEEL", "HINDALCO"],
    "Health": ["SUNPHARMA", "DRREDDY", "CIPLA", "APOLLOHOSP"],
    "Telecom": ["BHARTIARTL"],
}

_POS = set("""beat beats surge surges soar soars jump jumps rally rallies gain gains rise rises record high upgrade upgraded
outperform buy strong profit profits growth wins win order orders bags approval approves approved expands expansion
dividend bonus robust boost boosts higher upbeat bullish positive acquires partnership launch launches
rose risen soared jumped surged gained rallied climbs climbed advances advanced recovers recovery rebounds rebound""".split())
_NEG = set("""miss misses fall falls fell drop drops plunge plunges slump slumps crash decline declines loss losses weak
downgrade downgraded underperform sell cut cuts lower probe penalty fine fined fraud resigns resignation exit exits
default bearish negative warning concern concerns slowdown slows lawsuit raid tumble tumbles sink sinks
tumbled plunged slumped crashed sank declined dropped selloff slides slid skids tanks tanked""".split())


def sentiment(title: str):
    """Keyword sentiment (a rough guide, not a language model): +1 positive, -1 negative, 0 neutral."""
    text = (title or "").lower()
    # "X rises despite market crash": the clause after "despite" is context, not the news
    text = re.split(r"\b(despite|amid|even as)\b", text)[0]
    words = re.findall(r"[a-z]+", text)
    s = sum(w in _POS for w in words) - sum(w in _NEG for w in words)
    return 1 if s > 0 else -1 if s < 0 else 0


def _num(v):
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


def _series_stats(closes):
    """Change figures from a list of daily closes."""
    if len(closes) < 2:
        return {}
    last, prev = closes[-1], closes[-2]
    ago = lambda n: closes[-n - 1] if len(closes) > n else closes[0]
    return {"last": last, "chg": last - prev, "chg_pct": (last / prev - 1) * 100,
            "w1": (last / ago(5) - 1) * 100, "m1": (last / ago(21) - 1) * 100, "m3": (last / ago(63) - 1) * 100,
            "y1": (last / ago(250) - 1) * 100, "hi52": max(closes[-250:]), "lo52": min(closes[-250:]),
            "spark": [round(c, 4) for c in closes[-60:]]}


def _closes_many(tickers, period="1y"):
    import yfinance as yf

    df = yf.download(list(tickers), period=period, interval="1d", auto_adjust=False, actions=False,
                     group_by="ticker", threads=True, progress=False)
    out = {}
    for t in tickers:
        try:
            sub = df[t] if len(tickers) > 1 else df
            out[t] = [float(x) for x in sub["Close"].dropna().tolist()]
        except Exception:
            out[t] = []
    return out


def overview(demo=False):
    idx_t = [t for t, _, _ in INDICES] + [t for t, _ in SECTORS]
    stocks = [s for v in NIFTY50.values() for s in v]
    if demo:
        from .data import demo_candles
        closes = {t: [c["close"] for c in demo_candles(seed=sum(map(ord, t)) % 97, n=260)] for t in idx_t}
        sc = {s: [c["close"] for c in demo_candles(seed=sum(map(ord, s)) % 97, n=260)] for s in stocks}
    else:
        closes = _closes_many(idx_t)
        sc = _closes_many([s + ".NS" for s in stocks], period="3mo")
        sc = {k[:-3]: v for k, v in sc.items()}
    indices = [{"ticker": t, "name": n, "group": g, **_series_stats(closes.get(t, []))} for t, n, g in INDICES]
    sectors = [{"ticker": t, "name": n, **_series_stats(closes.get(t, []))} for t, n in SECTORS]
    heat, adv, dec, unch = [], 0, 0, 0
    for sector, syms in NIFTY50.items():
        for s in syms:
            st = _series_stats(sc.get(s, []))
            if not st:
                continue
            heat.append({"symbol": s, "sector": sector, "last": st["last"], "chg_pct": st["chg_pct"], "w1": st["w1"], "m1": st["m1"]})
            if st["chg_pct"] > 0.05:
                adv += 1
            elif st["chg_pct"] < -0.05:
                dec += 1
            else:
                unch += 1
    movers = sorted(heat, key=lambda x: x["chg_pct"])
    return {"indices": [i for i in indices if i.get("last")], "sectors": [s for s in sectors if s.get("last")],
            "heatmap": heat, "breadth": {"advancers": adv, "decliners": dec, "unchanged": unch, "universe": "Nifty 50"},
            "gainers": movers[::-1][:6], "losers": movers[:6], "meta": YAHOO_EOD}


def _df_rows(df, wanted, scale=1e7, n=5):
    """Pick rows from a yfinance statement (columns = period ends) in ₹ crore."""
    if df is None or getattr(df, "empty", True):
        return {"periods": [], "rows": []}
    cols = list(df.columns)[:n][::-1]
    periods = [c.strftime("%b %Y") if hasattr(c, "strftime") else str(c) for c in cols]
    rows = []
    for label, keys in wanted:
        key = next((k for k in keys if k in df.index), None)
        if key is None:
            continue
        vals = [_num(df.loc[key, c]) for c in cols]
        rows.append({"label": label, "values": [None if v is None else round(v / scale, 1) for v in vals]})
    return {"periods": periods, "rows": rows}


IS_ROWS = [("Revenue", ["Total Revenue", "Operating Revenue"]), ("Gross profit", ["Gross Profit"]),
           ("EBITDA", ["EBITDA", "Normalized EBITDA"]), ("Operating income", ["Operating Income"]),
           ("Net income", ["Net Income", "Net Income Common Stockholders"]), ("EPS (₹)", ["Diluted EPS", "Basic EPS"])]
BS_ROWS = [("Total assets", ["Total Assets"]), ("Total debt", ["Total Debt"]), ("Cash", ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]),
           ("Shareholders' equity", ["Stockholders Equity", "Common Stock Equity"])]
CF_ROWS = [("Operating cash flow", ["Operating Cash Flow"]), ("Capex", ["Capital Expenditure"]), ("Free cash flow", ["Free Cash Flow"]),
           ("Dividends paid", ["Cash Dividends Paid", "Common Stock Dividend Paid"])]


def financials(ysym):
    import yfinance as yf

    t = yf.Ticker(ysym)
    def get(attr):
        try:
            return getattr(t, attr)
        except Exception:
            return None
    inc, qinc, bs, cf = get("income_stmt"), get("quarterly_income_stmt"), get("balance_sheet"), get("cash_flow")
    annual = _df_rows(inc, IS_ROWS)
    # EPS is per share, not crore
    for r in annual["rows"]:
        if r["label"].startswith("EPS"):
            r["values"] = [None if v is None else round(v * 1e7, 2) for v in r["values"]]
    quarterly = _df_rows(qinc, IS_ROWS, n=6)
    for r in quarterly["rows"]:
        if r["label"].startswith("EPS"):
            r["values"] = [None if v is None else round(v * 1e7, 2) for v in r["values"]]
    balance, cash = _df_rows(bs, BS_ROWS), _df_rows(cf, CF_ROWS)
    # ratio trends
    def row(tbl, label):
        return next((r["values"] for r in tbl["rows"] if r["label"] == label), None)
    ratios = []
    rev, ni, op = row(annual, "Revenue"), row(annual, "Net income"), row(annual, "Operating income")
    eq, debt = row(balance, "Shareholders' equity"), row(balance, "Total debt")
    def ratio(a, b, mult=100):
        if not a or not b:
            return None
        return [None if (x is None or y in (None, 0)) else round(x / y * mult, 1) for x, y in zip(a, b)]
    if rev and ni:
        ratios.append({"label": "Net margin %", "values": ratio(ni, rev)})
    if rev and op:
        ratios.append({"label": "Operating margin %", "values": ratio(op, rev)})
    if rev:
        ratios.append({"label": "Revenue growth %", "values": [None] + [None if (a in (None, 0) or b is None) else round((b / a - 1) * 100, 1) for a, b in zip(rev, rev[1:])]})
    if ni and eq and len(eq) == len(ni) and annual["periods"] == balance["periods"]:
        ratios.append({"label": "Return on equity %", "values": ratio(ni, eq)})
    if debt and eq and balance["periods"]:
        ratios.append({"label": "Debt / equity", "values": ratio(debt, eq, 1), "periods": balance["periods"]})
    return {"annual": annual, "quarterly": quarterly, "balance": balance, "cashflow": cash,
            "ratios": {"periods": annual["periods"], "rows": ratios}, "unit": "₹ crore", "meta": YAHOO_FUND}


def describe(ysym):
    import yfinance as yf

    t = yf.Ticker(ysym)
    def safe(fn, default=None):
        try:
            return fn()
        except Exception:
            return default
    info = safe(lambda: t.info, {}) or {}
    targets = safe(lambda: t.analyst_price_targets, {}) or {}
    rec = safe(lambda: t.recommendations_summary)
    recs = None
    if rec is not None and not getattr(rec, "empty", True):
        r0 = rec.iloc[0]
        recs = {k: int(_num(r0.get(k)) or 0) for k in ("strongBuy", "buy", "hold", "sell", "strongSell")}
    holders = []
    mh = safe(lambda: t.major_holders)
    if mh is not None and not getattr(mh, "empty", True):
        for k, v in mh.iloc[:, 0].items():
            if "Percent" in str(k):
                holders.append({"label": re.sub(r"(?<!^)(?=[A-Z])", " ", str(k)).capitalize(), "value": round((_num(v) or 0) * 100, 2)})
    inst = []
    ih = safe(lambda: t.institutional_holders)
    if ih is not None and not getattr(ih, "empty", True):
        for _, r in ih.head(8).iterrows():
            inst.append({"holder": r.get("Holder"), "pct": round((_num(r.get("pctHeld")) or 0) * 100, 2)})
    officers = [{"name": o.get("name"), "title": o.get("title")} for o in (info.get("companyOfficers") or [])[:6]]
    keys = [("Market cap", "marketCap", "cr"), ("Enterprise value", "enterpriseValue", "cr"), ("P/E (ttm)", "trailingPE", "x"),
            ("P/E (fwd)", "forwardPE", "x"), ("P/B", "priceToBook", "x"), ("EV/EBITDA", "enterpriseToEbitda", "x"),
            ("EPS (ttm)", "trailingEps", "rs"), ("Dividend yield", "dividendYield", "pctraw"), ("ROE", "returnOnEquity", "pct"),
            ("ROA", "returnOnAssets", "pct"), ("Op. margin", "operatingMargins", "pct"), ("Net margin", "profitMargins", "pct"),
            ("Revenue growth", "revenueGrowth", "pct"), ("Earnings growth", "earningsGrowth", "pct"), ("Debt/Equity", "debtToEquity", "x"),
            ("Current ratio", "currentRatio", "x"), ("Beta", "beta", "x"), ("Shares out", "sharesOutstanding", "crn"),
            ("Avg volume (3m)", "averageVolume", "n"), ("Book value", "bookValue", "rs")]
    stats = []
    for label, k, kind in keys:
        v = _num(info.get(k))
        if v is None:
            continue
        txt = {"cr": f"₹{v / 1e7:,.0f} Cr", "x": f"{v:,.2f}", "rs": f"₹{v:,.2f}", "pct": f"{v * 100:.1f}%",
               "pctraw": f"{v:.2f}%", "crn": f"{v / 1e7:,.1f} Cr", "n": f"{v:,.0f}"}[kind]
        stats.append({"label": label, "value": txt})
    return {
        "name": info.get("longName") or info.get("shortName") or ysym, "sector": info.get("sector"),
        "industry": info.get("industry"), "summary": info.get("longBusinessSummary"), "website": info.get("website"),
        "employees": info.get("fullTimeEmployees"), "city": info.get("city"), "officers": officers, "stats": stats,
        "targets": {k: _num(targets.get(k)) for k in ("current", "low", "mean", "median", "high")} if targets else None,
        "analysts": info.get("numberOfAnalystOpinions"), "recommendation": info.get("recommendationKey"), "recs": recs,
        "holders": holders, "institutions": inst, "isin": (lambda i: i if i and i != "-" else None)(safe(lambda: t.isin)), "meta": YAHOO_FUND,
    }


def events(ysym):
    import yfinance as yf

    t = yf.Ticker(ysym)
    out = {"upcoming": [], "dividends": [], "splits": [], "earnings": [], "meta": YAHOO_FUND}
    try:
        cal = t.calendar or {}
        for k, v in cal.items():
            if v in (None, [], ""):
                continue
            vals = v if isinstance(v, list) else [v]
            def fmt(x):
                f = _num(x)
                if f is None:
                    return str(x)
                if abs(f) >= 1e7:
                    return f"₹{f / 1e7:,.0f} Cr"
                return f"{f:,.2f}"
            out["upcoming"].append({"label": k, "value": ", ".join(fmt(x) for x in vals)})
    except Exception:
        pass
    try:
        d = t.dividends
        out["dividends"] = [{"date": i.strftime("%Y-%m-%d"), "amount": round(float(x), 2)} for i, x in d.tail(12).items()][::-1]
    except Exception:
        pass
    try:
        s = t.splits
        out["splits"] = [{"date": i.strftime("%Y-%m-%d"), "ratio": float(x)} for i, x in s.tail(6).items()][::-1]
    except Exception:
        pass
    try:
        e = t.earnings_dates
        if e is not None and not e.empty:
            for i, r in e.head(8).iterrows():
                out["earnings"].append({"date": i.strftime("%Y-%m-%d"), "eps_est": _num(r.get("EPS Estimate")),
                                        "eps": _num(r.get("Reported EPS")), "surprise": _num(r.get("Surprise(%)"))})
    except Exception:
        pass
    return out


def peers(ysym, industry_map, limit=8):
    """Stocks in the same NSE industry (from the Nifty 500 list) compared side by side."""
    import yfinance as yf

    sym = ysym.split(".")[0]
    ind = industry_map.get(sym)
    if not ind:
        return {"industry": None, "rows": [], "meta": YAHOO}
    group = [s for s, i in industry_map.items() if i == ind]
    group = [sym] + [s for s in group if s != sym][:40]

    def one(s):
        try:
            info = yf.Ticker(s + ".NS").info or {}
        except Exception:
            info = {}
        g = lambda k: _num(info.get(k))
        return {"symbol": s, "name": info.get("shortName") or s, "yindustry": info.get("industry"), "price": g("currentPrice") or g("regularMarketPrice"),
                "mcap_cr": (g("marketCap") or 0) / 1e7 or None, "pe": g("trailingPE"), "pb": g("priceToBook"),
                "roe": (g("returnOnEquity") or 0) * 100 if g("returnOnEquity") is not None else None,
                "margin": (g("profitMargins") or 0) * 100 if g("profitMargins") is not None else None,
                "rev_growth": (g("revenueGrowth") or 0) * 100 if g("revenueGrowth") is not None else None,
                "div_yield": g("dividendYield"), "y1": (g("52WeekChange") or 0) * 100 if g("52WeekChange") is not None else None}
    with ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(one, group))
    me = rows[0]
    # NSE industries are broad ("Capital Goods"); put Yahoo's narrower industry match first
    same = [r for r in rows[1:] if me.get("yindustry") and r.get("yindustry") == me["yindustry"]]
    other = [r for r in rows[1:] if r not in same]
    rest = sorted(same, key=lambda r: r["mcap_cr"] or 0, reverse=True)
    rest += sorted(other, key=lambda r: r["mcap_cr"] or 0, reverse=True)[: max(0, limit - len(rest))]
    label = f"{me['yindustry']} (within NSE's {ind})" if same else ind
    return {"industry": label, "rows": [me] + rest[: max(limit, len(same))], "meta": YAHOO}


def market_news(count=25):
    from .data import _google_news

    seen, out = set(), []
    for q in ("Sensex Nifty stock market today", "NSE stocks to watch", "RBI SEBI market India"):
        for n in _google_news(q, 15):
            k = n["title"].lower()[:70]
            if k in seen:
                continue
            seen.add(k)
            out.append({**n, "sentiment": sentiment(n["title"])})
    out.sort(key=lambda n: str(n.get("date") or ""), reverse=True)
    return {"items": out[:count], "meta": {"source": "Google News RSS", "delay": "minutes", "sentiment": "keyword-based"}}
