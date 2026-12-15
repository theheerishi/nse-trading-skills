"""Walk-forward accuracy check for the simulation.

At many past dates the model sees only the prices up to that date, predicts
(a) the chance the target is hit before the stop within `horizon` sessions and
(b) a price range for the close `horizon` sessions later. We then look at what
really happened and score the predictions:

- calibration: of all the times it said ~30%, how often did it really happen?
- Brier score vs a no-skill guess (always saying the stock's average hit rate),
- range hit rate: the 90% range should contain the real price ~90% of the time,
  the 50% range ~50% of the time.

Several model variants are scored so the best one can be chosen honestly.
Windows overlap (one test every `step` days, each looking `horizon` days ahead),
so the results are less independent than the count suggests.
"""
from __future__ import annotations

import math

import numpy as np

from .analysis import atr, build_plan, day_moves
from .sim import simulate

MODELS = {
    "recent_vol": "Last year's days, rescaled to recent volatility, no trend",
    "year_nodrift": "Last year's days as they were, no trend",
    "year_drift": "Last year's days including its trend",
    "quarter_nodrift": "Only the last 3 months' days, no trend",
}
DEFAULT_MODEL = "recent_vol"


def prepare_moves(hist, model):
    if model == "quarter_nodrift":
        m = np.asarray(day_moves(hist, lookback=63), dtype=np.float64)
    else:
        m = np.asarray(day_moves(hist, lookback=250), dtype=np.float64)
    if model == "year_drift":
        return m
    m = m - m[:, 3].mean()
    if model == "recent_vol":
        closes = m[:, 3]
        lam, var = 0.94, float(np.var(closes))
        for r in closes[-60:]:  # RiskMetrics-style EWMA volatility
            var = lam * var + (1 - lam) * r * r
        scale = math.sqrt(var) / (float(np.std(closes)) or 1e-9)
        m = m * min(max(scale, 0.5), 2.0)
    return m


def predict(hist, price, stop, target, model, horizon, n_paths, seed=11):
    m = prepare_moves(hist, model)
    s = simulate(m.tolist(), price, stop, target, 1, horizon=horizon, n_paths=n_paths, drift="historical", seed=seed)
    return {"p_target": s["p_target"], "p_stop": s["p_stop"],
            "q": {k: s["cone"][k][-1] for k in ("5", "25", "50", "75", "95")}}


def real_outcome(fut, price, stop, target):
    for c in fut:
        if c["open"] <= stop:
            return -1
        if c["open"] >= target:
            return 1
        if c["low"] <= stop:
            return -1
        if c["high"] >= target:
            return 1
    return 0


def levels(hist, price):
    """The plan's stop/target when they bracket today's price, else an ATR bracket (1.5 ATR / 3 ATR)."""
    try:
        p = build_plan(hist, price)
        if p["stop"] < price < p["target"]:
            return p["stop"], p["target"], "plan"
    except Exception:
        pass
    a = [x for x in atr(hist) if x][-1]
    return price - 1.5 * a, price + 3 * a, "atr"


def walk_forward(candles, horizon=10, step=3, n_paths=10_000, lookback_days=250, models=None):
    models = models or list(MODELS)
    n = len(candles)
    start = max(260, n - horizon - lookback_days)
    rows = []
    for t in range(start, n - horizon, step):
        hist = candles[: t + 1]
        price = hist[-1]["close"]
        stop, target, kind = levels(hist, price)
        fut = candles[t + 1 : t + 1 + horizon]
        actual = real_outcome(fut, price, stop, target)
        row = {"date": hist[-1]["date"], "price": price, "stop": round(stop, 2), "target": round(target, 2),
               "levels": kind, "hit": int(actual == 1), "outcome": actual, "close_after": fut[-1]["close"], "pred": {}}
        for mdl in models:
            row["pred"][mdl] = predict(hist, price, stop, target, mdl, horizon, n_paths, seed=t)
        rows.append(row)
    return rows


def score(rows, model):
    if not rows:
        return None
    p = np.array([r["pred"][model]["p_target"] for r in rows])
    y = np.array([r["hit"] for r in rows], dtype=float)
    brier = float(np.mean((p - y) ** 2))
    base = float(np.mean((y.mean() - y) ** 2)) or 1e-9
    bins = []
    for lo in np.arange(0, 1.0, 0.1):
        sel = (p >= lo) & (p < lo + 0.1 if lo < 0.9 else p <= 1.0)
        if sel.sum():
            bins.append({"from": round(lo * 100), "to": round(lo * 100 + 10), "n": int(sel.sum()),
                         "predicted": round(float(p[sel].mean()) * 100, 1), "actual": round(float(y[sel].mean()) * 100, 1)})
    cal_err = sum(b["n"] * abs(b["predicted"] - b["actual"]) for b in bins) / len(rows)
    close = np.array([r["close_after"] for r in rows])
    q = {k: np.array([r["pred"][model]["q"][k] for r in rows]) for k in ("5", "25", "75", "95")}
    cov90 = float(np.mean((close >= q["5"]) & (close <= q["95"]))) * 100
    cov50 = float(np.mean((close >= q["25"]) & (close <= q["75"]))) * 100
    acc = max(0.0, 100 - 1.5 * cal_err - 0.75 * (abs(cov90 - 90) + abs(cov50 - 50)))
    grade = "A" if acc >= 85 else "B" if acc >= 72 else "C" if acc >= 58 else "D"
    return {"model": model, "label": MODELS[model], "n": len(rows),
            "predicted_avg": round(float(p.mean()) * 100, 1), "actual_rate": round(float(y.mean()) * 100, 1),
            "brier": round(brier, 4), "brier_skill": round((1 - brier / base) * 100, 1),
            "calibration_error": round(cal_err, 1), "bins": bins,
            "range90_hit": round(cov90, 1), "range50_hit": round(cov50, 1),
            "accuracy": round(acc, 1), "grade": grade}


def weak_spots(sc):
    """Plain-language notes on where the model was off for this stock."""
    out = []
    gap = sc["predicted_avg"] - sc["actual_rate"]
    if gap > 5:
        out.append(f"Too hopeful: it gave the target {sc['predicted_avg']:.0f}% on average, but it was hit {sc['actual_rate']:.0f}% of the time.")
    elif gap < -5:
        out.append(f"Too cautious: it gave the target {sc['predicted_avg']:.0f}% on average, but it was hit {sc['actual_rate']:.0f}% of the time.")
    if sc["range90_hit"] < 84:
        out.append(f"Surprises were bigger than modelled: the real price landed outside the 90% range {100 - sc['range90_hit']:.0f}% of the time.")
    elif sc["range90_hit"] > 96:
        out.append("The price ranges were wider than needed (the stock moved less than modelled).")
    if sc["brier_skill"] < 0:
        out.append("Its odds were no better than always guessing the stock's average hit rate.")
    if sc["n"] < 40:
        out.append("Few tests, so these scores are rough.")
    return out or ["No big misses found for this stock."]


def report(candles, horizon=10, step=3, n_paths=10_000):
    rows = walk_forward(candles, horizon=horizon, step=step, n_paths=n_paths)
    scores = [score(rows, m) for m in MODELS]
    best = max(scores, key=lambda s: (s["accuracy"], -s["brier"]))
    default = next(s for s in scores if s["model"] == DEFAULT_MODEL)
    recent = [{"date": r["date"], "price": r["price"], "stop": r["stop"], "target": r["target"],
               "said": round(r["pred"][DEFAULT_MODEL]["p_target"] * 100), "outcome": r["outcome"],
               "close_after": r["close_after"], "lo90": round(r["pred"][DEFAULT_MODEL]["q"]["5"], 2),
               "hi90": round(r["pred"][DEFAULT_MODEL]["q"]["95"], 2)} for r in rows]
    for sc in scores:
        sc["weak_spots"] = weak_spots(sc)
    return {"horizon": horizon, "step": step, "paths_per_test": n_paths, "tests": len(rows),
            "total_paths": len(rows) * len(MODELS) * n_paths,
            "default": default, "best": best, "models": scores, "history": recent}


def quick_grade(candles, n_paths=4000):
    """Accuracy of the default model only, for ranking picks quickly."""
    if len(candles) < 300:
        return {"grade": "?", "accuracy": None, "tests": 0, "note": "Too little history to test"}
    rows = walk_forward(candles, n_paths=n_paths, models=[DEFAULT_MODEL])
    if len(rows) < 20:
        return {"grade": "?", "accuracy": None, "tests": len(rows), "note": "Too little history to test"}
    sc = score(rows, DEFAULT_MODEL)
    return {"grade": sc["grade"], "accuracy": sc["accuracy"], "tests": len(rows), "note": None}


def _main(argv):
    """python -m dashboard.calibrate SYM [SYM ...]: pooled scores across stocks, to choose the default model."""
    from .data import fetch_many, normalise_symbol

    syms = [normalise_symbol(s) for s in argv] or ["RELIANCE.NS", "BEL.NS", "KOTAKBANK.NS"]
    data = fetch_many(syms)
    pooled = []
    for s, c in data.items():
        if len(c) < 300:
            continue
        rows = walk_forward(c)
        pooled += rows
        line = "  ".join(f"{m}: {score(rows, m)['accuracy']:.0f}" for m in MODELS)
        print(f"{s:16s} tests={len(rows):3d}  {line}")
    print(f"\nPooled over {len(pooled)} tests:")
    for m in MODELS:
        sc = score(pooled, m)
        print(f"  {m:16s} accuracy={sc['accuracy']:5.1f} grade={sc['grade']} brier={sc['brier']:.4f} "
              f"skill={sc['brier_skill']:+.1f}% cal_err={sc['calibration_error']:.1f}pp "
              f"said={sc['predicted_avg']:.1f}% real={sc['actual_rate']:.1f}% range90={sc['range90_hit']:.0f}% range50={sc['range50_hit']:.0f}%")


if __name__ == "__main__":
    import sys

    _main(sys.argv[1:])
