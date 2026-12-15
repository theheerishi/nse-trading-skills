"""Monte Carlo scenarios for one swing trade.

Each simulated path replays whole past trading days of the stock in random
order (a bootstrap of its own daily open/high/low/close moves), starting from
the entry price, for `horizon` trading days. A path exits:

- at the open if it gaps through the stop or the target,
- at the stop if the day's low reaches it (checked before the target, which
  is the cautious assumption when both are hit on the same day),
- at the target if the day's high reaches it,
- otherwise at the close of the last day (time exit).

Profit and loss is after Groww delivery charges for every path. This is a
model of what the past volatility allows, not a forecast: it knows nothing
about news, results or the market's direction.
"""

from __future__ import annotations

import numpy as np

from .analysis import CHARGES


def _charges_np(buy_value, sell_value, c=CHARGES):
    def brokerage(v):
        return np.minimum(c["brokerage_max"], np.maximum(c["brokerage_min"], v * c["brokerage_pct"]))

    b = brokerage(buy_value) + brokerage(sell_value)
    turnover = buy_value + sell_value
    stt = turnover * c["stt_pct"]
    exch = turnover * c["exchange_pct"]
    sebi = turnover * c["sebi_pct"]
    stamp = buy_value * c["stamp_buy_pct"]
    dp = c["dp_sell"]
    gst = (b + exch + sebi + dp) * c["gst_pct"]
    return b + stt + exch + sebi + stamp + dp + gst


def simulate(moves, entry, stop, target, qty, horizon=10, n_paths=1_000_000,
             drift="none", seed=7, chunk=250_000):
    """Run n_paths scenarios. `moves` is a list of [open, high, low, close]
    log moves from the previous close (see analysis.day_moves).

    drift="none" removes the stock's average daily move so the model assumes
    no edge; drift="historical" keeps it (a strong past trend then carries on
    in every path, which flatters recent winners).
    """
    m = np.asarray(moves, dtype=np.float64)
    if len(m) < 20:
        raise ValueError("Not enough history to simulate.")
    if drift == "none":
        m = m - m[:, 3].mean()
    rng = np.random.default_rng(seed)

    pnl = np.empty(n_paths, dtype=np.float32)
    outcome = np.empty(n_paths, dtype=np.int8)  # 1 target, -1 stop, 0 time exit
    days_held = np.empty(n_paths, dtype=np.int16)
    # Unconstrained price at each day, for the scenario cone (no exits).
    cone = np.empty((horizon, n_paths), dtype=np.float32)

    for s in range(0, n_paths, chunk):
        n = min(chunk, n_paths - s)
        price = np.full(n, float(entry))
        free = np.full(n, float(entry))
        alive = np.ones(n, dtype=bool)
        exit_px = np.zeros(n)
        res = np.zeros(n, dtype=np.int8)
        held = np.full(n, horizon, dtype=np.int16)
        for d in range(horizon):
            k = rng.integers(0, len(m), size=n)
            o, h, l, c = (np.exp(m[k, j]) for j in range(4))
            op, hi, lo, cl = price * o, price * h, price * l, price * c
            gap_stop = alive & (op <= stop)
            gap_tgt = alive & ~gap_stop & (op >= target)
            hit_stop = alive & ~gap_stop & ~gap_tgt & (lo <= stop)
            hit_tgt = alive & ~gap_stop & ~gap_tgt & ~hit_stop & (hi >= target)
            exit_px[gap_stop | gap_tgt] = op[gap_stop | gap_tgt]
            exit_px[hit_stop] = stop
            exit_px[hit_tgt] = target
            res[gap_stop | hit_stop] = -1
            res[gap_tgt | hit_tgt] = 1
            done = gap_stop | gap_tgt | hit_stop | hit_tgt
            held[done] = d + 1
            alive &= ~done
            price = cl
            free = free * c
            cone[d, s : s + n] = free
        exit_px[alive] = price[alive]
        buy_val = entry * qty
        sell_val = exit_px * qty
        pnl[s : s + n] = (sell_val - buy_val - _charges_np(buy_val, sell_val)).astype(np.float32)
        outcome[s : s + n] = res
        days_held[s : s + n] = held

    q = [5, 25, 50, 75, 95]
    cone_q = np.percentile(cone, q, axis=1)  # shape (5, horizon)
    hist_counts, hist_edges = np.histogram(pnl, bins=60)
    return {
        "n_paths": int(n_paths),
        "horizon": int(horizon),
        "drift": drift,
        "p_target": float((outcome == 1).mean()),
        "p_stop": float((outcome == -1).mean()),
        "p_time": float((outcome == 0).mean()),
        "ev": float(pnl.mean()),
        "pnl_pct": {str(p): float(v) for p, v in zip(q, np.percentile(pnl, q))},
        "p_profit": float((pnl > 0).mean()),
        "avg_days_held": float(days_held.mean()),
        "cone": {str(p): [float(x) for x in row] for p, row in zip(q, cone_q)},
        "hist": {"counts": hist_counts.tolist(), "edges": [float(e) for e in hist_edges]},
    }
