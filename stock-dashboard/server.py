"""NSE stock planner: JSON API + the React app (web/dist).

Run:  uvicorn server:app --port 8000   (then open http://localhost:8000)
Analysis only: nothing here places orders.
"""
from __future__ import annotations

import json
import math
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from dashboard import analysis, calibrate, data, explain, picks, sim, trades

IST = timezone(timedelta(hours=5, minutes=30))
DEMO = os.environ.get("STOCK_PLANNER_DEMO") == "1"
TTL = 900
app = FastAPI(title="NSE stock planner")


def clean(o):
    """Make numpy / NaN values JSON-safe."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if hasattr(o, "tolist"):
        return clean(o.tolist())
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    return o


_cache: dict = {}
_lock = threading.Lock()


def cached(key, fn, ttl=TTL):
    with _lock:
        hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    val = fn()
    with _lock:
        _cache[key] = (time.time(), val)
    return val


def _demo_candles(sym):
    return data.demo_candles(seed=sum(map(ord, sym)) % 97)


def market(ysym: str):
    def load():
        if DEMO:
            return {"candles": _demo_candles(ysym), "profile": {
                "name": f"Demo {ysym.split('.')[0]} (synthetic prices)", "sector": "Demo", "industry": None,
                "live_price": None, "fundamentals": []}, "news": []}
        candles = data.fetch_candles(ysym)
        profile = data.fetch_profile(ysym)
        try:
            news = data.fetch_news(ysym, profile["name"])
        except Exception:
            news = []
        return {"candles": candles, "profile": profile, "news": news}
    return cached(("mkt", ysym), load)


def now_ist():
    return datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")


@app.get("/api/meta")
def meta():
    return {"demo": DEMO, "watchlist": ["BANKINDIA", "KOTAKBANK", "BEL"], "popular": [p.replace(".NS", "") for p in data.POPULAR],
            "charges": analysis.CHARGES, "glossary": explain.GLOSSARY}


@app.get("/api/stock/{symbol}")
def stock(symbol: str, budget: float = Query(2000.0, gt=0, le=1e8)):
    try:
        ysym = data.normalise_symbol(symbol)
    except ValueError as e:
        raise HTTPException(400, str(e))
    try:
        mkt = market(ysym)
    except Exception as e:
        raise HTTPException(502, f"Could not load {ysym}: {e}")
    candles = mkt["candles"]
    if len(candles) < 60:
        raise HTTPException(404, f"No price history found for {ysym}. Check the symbol (e.g. RELIANCE, BEL).")
    price = mkt["profile"].get("live_price") or candles[-1]["close"]
    a = analysis.analyse(candles, price=price, budget=budget)
    v = explain.verdict(price, a["indicators"], a["plan"], budget)
    bt = cached(("bt", ysym, budget), lambda: picks.backtest(candles, budget))
    prev = candles[-2]["close"] if len(candles) > 1 else price
    return clean({
        "symbol": ysym, "ticker": ysym.split(".")[0], "price": price,
        "change": price - prev, "change_pct": (price - prev) / prev * 100 if prev else 0,
        "profile": mkt["profile"], "news": mkt["news"],
        "candles": [{k: c[k] for k in ("date", "open", "high", "low", "close", "volume")} for c in candles[-500:]],
        "series": a["series"], "indicators": a["indicators"], "plan": a["plan"], "verdict": v,
        "indicator_rows": explain.indicator_rows(price, a["indicators"]),
        "backtest": bt, "fetched": now_ist(), "demo": DEMO,
    })


@app.get("/api/sim/{symbol}")
def simulate(symbol: str, entry: float, stop: float, target: float, qty: int,
             horizon: int = Query(10, ge=1, le=60), paths: int = Query(1_000_000, ge=1000, le=2_000_000),
             drift: str = Query("none", pattern="^(none|historical)$")):
    ysym = data.normalise_symbol(symbol)
    candles = market(ysym)["candles"]
    model = calibrate.DEFAULT_MODEL if drift == "none" else "year_drift"
    moves = calibrate.prepare_moves(candles, model).tolist()
    key = ("sim", ysym, entry, stop, target, qty, horizon, paths, drift)
    out = cached(key, lambda: sim.simulate(moves, entry, stop, target, qty, horizon=horizon,
                                           n_paths=paths, drift="historical"))
    return clean({**out, "model": calibrate.MODELS[model]})


@app.get("/api/accuracy/{symbol}")
def accuracy(symbol: str, horizon: int = Query(10, ge=3, le=30)):
    ysym = data.normalise_symbol(symbol)
    candles = market(ysym)["candles"]
    if len(candles) < 300:
        raise HTTPException(404, "Need about 14 months of prices to test the model on this stock.")
    return clean(cached(("acc", ysym, horizon), lambda: calibrate.report(candles, horizon=horizon), ttl=6 * 3600))


# ---- live mode: today's price + simulation from the current price ----

def market_status():
    now = datetime.now(IST)
    open_ = now.weekday() < 5 and (9, 15) <= (now.hour, now.minute) < (15, 30)
    return {"open": open_, "now": now.strftime("%I:%M:%S %p IST"),
            "note": "Market open (NSE 9:15 AM to 3:30 PM IST, Mon to Fri)" if open_ else
                    "Market closed: showing the last prices. Live updates resume at 9:15 AM IST on the next trading day."}


@app.get("/api/live/{symbol}")
def live(symbol: str, budget: float = Query(2000.0, gt=0, le=1e8), horizon: int = Query(10, ge=1, le=60),
         paths: int = Query(1_000_000, ge=1000, le=2_000_000)):
    try:
        ysym = data.normalise_symbol(symbol)
    except ValueError as e:
        raise HTTPException(400, str(e))
    mkt = market(ysym)
    candles = list(mkt["candles"])
    if DEMO:
        intra = data.demo_intraday(candles[-1]["close"], seed=sum(map(ord, ysym)))
    else:
        intra = cached(("intra", ysym), lambda: data.fetch_intraday(ysym), ttl=15)
    if not intra:
        raise HTTPException(404, "No prices for today yet.")
    price = intra["last"]
    # put today's session into the daily candles so the plan sees it
    today = {"date": intra["date"], "open": intra["open"], "high": intra["high"], "low": intra["low"],
             "close": price, "volume": candles[-1].get("volume", 0)}
    if candles and candles[-1]["date"] == intra["date"]:
        candles[-1] = today
    elif intra["date"] != "demo":
        candles.append(today)
    plan = analysis.build_plan(candles, price, budget)
    ind = analysis.indicator_snapshot(candles)
    v = explain.verdict(price, ind, plan, budget)
    qty_now = int(budget // price) if price > 0 else 0
    now_sim = None
    if qty_now and plan["stop"] < price < plan["target"]:
        moves = calibrate.prepare_moves(candles, calibrate.DEFAULT_MODEL).tolist()
        now_sim = sim.simulate(moves, price, plan["stop"], plan["target"], qty_now, horizon=horizon,
                               n_paths=paths, drift="historical", seed=int(time.time()) % 100000)
        now_sim.pop("cone", None)
        now_sim.pop("hist", None)
    return clean({"symbol": ysym, "price": price, "intraday": intra, "market": market_status(),
                  "plan": plan, "verdict": {k: v[k] for k in ("label", "tone", "headline", "score", "out_of")},
                  "qty_now": qty_now, "now_sim": now_sim,
                  "now_note": None if now_sim else "Price is outside the stop-to-target range, so buying now has no plan."})


# ---- picks scan (runs in the background, results cached on disk for the day) ----

SCAN_FILE = Path(trades.journal_path()).parent / "picks.json"
_scan = {"running": False, "done": 0, "total": 0, "universe": "", "started": None, "error": None}


def _run_scan(budget: float, limit: int | None, custom: list | None = None, custom_label: str = ""):
    try:
        if custom:
            syms, label = custom, custom_label or f"Your list ({len(custom)} stocks)"
        elif DEMO:
            syms, label = [f"DEMO{i}" for i in range(1, 41)], "40 demo stocks (synthetic)"
        else:
            syms, label = picks.nse_universe()
        if limit:
            syms = syms[:limit]
        _scan.update(total=len(syms), done=0, universe=label)
        results = []
        for i in range(0, len(syms), 50):
            batch = [s if s.endswith((".NS", ".BO")) else s + ".NS" for s in syms[i:i + 50]]
            got = {s: _demo_candles(s) for s in batch} if DEMO else data.fetch_many(batch)
            for s, rows in got.items():
                if len(rows) >= 260:
                    try:
                        results.append(picks.evaluate(s.split(".")[0], rows, budget))
                    except Exception:
                        pass
                _scan["done"] += 1
        by_sym = {}
        top = picks.rank(results, top=15) + picks.near_misses(results)
        for r in top:
            ys = r["symbol"] + ".NS"
            rows = _demo_candles(ys) if DEMO else data.fetch_candles(ys)
            by_sym[r["symbol"]] = calibrate.quick_grade(rows)
        for r in results:
            if r["symbol"] in by_sym:
                r["sim_grade"] = by_sym[r["symbol"]]
        out = {"when": now_ist(), "ts": time.time(), "budget": budget, "universe": label,
               "scanned": len(results), "picks": picks.rank(results, top=15),
               "near": picks.near_misses(results),
               "all": sorted(results, key=lambda r: r["score"], reverse=True)}
        SCAN_FILE.parent.mkdir(parents=True, exist_ok=True)
        SCAN_FILE.write_text(json.dumps(clean(out)))
    except Exception as e:
        _scan["error"] = str(e)
    finally:
        _scan["running"] = False


class ScanIn(BaseModel):
    symbols: list[str] = []
    label: str = ""


@app.post("/api/picks/scan")
def start_scan(budget: float = Query(2000.0, gt=0), limit: int | None = Query(None, ge=5, le=600),
               body: ScanIn | None = None):
    if _scan["running"]:
        return _scan
    custom = []
    for s in (body.symbols if body else [])[:1000]:
        try:
            custom.append(data.normalise_symbol(s))
        except ValueError:
            pass
    custom = list(dict.fromkeys(custom))
    if body and body.symbols and not custom:
        raise HTTPException(400, "None of those look like NSE symbols.")
    _scan.update(running=True, error=None, started=now_ist(), done=0, total=0)
    threading.Thread(target=_run_scan, args=(budget, limit, custom or None, body.label if body else ""),
                     daemon=True).start()
    return _scan


@app.get("/api/picks")
def get_picks():
    res = json.loads(SCAN_FILE.read_text()) if SCAN_FILE.exists() else None
    return {"status": _scan, "result": res}


# ---- trade journal ----

class TradeIn(BaseModel):
    symbol: str
    buy_date: str
    buy_price: float
    qty: int
    stop: float | None = None
    target: float | None = None
    notes: str = ""


class CloseIn(BaseModel):
    sell_date: str
    sell_price: float


def _price_now(sym):
    try:
        return market(data.normalise_symbol(sym))["candles"][-1]["close"]
    except Exception:
        return None


@app.get("/api/trades")
def list_trades():
    rows = trades.load()
    out = []
    for t in rows:
        price = None if t.get("sell_price") else _price_now(t["symbol"])
        out.append({**t, **trades.status(t, price)})
    return clean(out)


@app.post("/api/trades")
def add_trade(t: TradeIn):
    rows = trades.load()
    rows.append(trades.new_trade(t.symbol, t.buy_date, t.buy_price, t.qty, t.stop, t.target, t.notes))
    trades.save(rows)
    return {"ok": True}


@app.post("/api/trades/{tid}/close")
def close_trade(tid: str, c: CloseIn):
    rows = trades.load()
    for t in rows:
        if t["id"] == tid:
            t["sell_date"], t["sell_price"] = c.sell_date, c.sell_price
    trades.save(rows)
    return {"ok": True}


@app.delete("/api/trades/{tid}")
def delete_trade(tid: str):
    trades.save([t for t in trades.load() if t["id"] != tid])
    return {"ok": True}


# ---- the React app ----
DIST = Path(__file__).parent / "web" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = DIST / path
        if path and f.is_file():
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
else:
    @app.get("/")
    def root():
        return JSONResponse({"msg": "API is up. Build the web app: cd web && npm install && npm run build"})
