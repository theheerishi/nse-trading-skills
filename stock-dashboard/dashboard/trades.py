"""A simple trade journal kept in a CSV file.

Locally it lives in ~/.nse-stock-planner/trades.csv (or $STOCK_PLANNER_DATA).
On a hosted app the disk is wiped on restart, so the page offers a CSV
download and upload to keep your journal.
"""

from __future__ import annotations

import csv
import io
import os
import uuid
from pathlib import Path

from . import analysis

FIELDS = ["id", "symbol", "buy_date", "buy_price", "qty", "stop", "target", "sell_date", "sell_price", "notes"]
NUMERIC = {"buy_price", "stop", "target", "sell_price"}


def journal_path() -> Path:
    base = os.environ.get("STOCK_PLANNER_DATA") or os.path.join(os.path.expanduser("~"), ".nse-stock-planner")
    return Path(base) / "trades.csv"


def _clean(row: dict) -> dict:
    out = {k: (row.get(k) or "") for k in FIELDS}
    for k in NUMERIC:
        out[k] = float(out[k]) if str(out[k]).strip() not in ("", "None", "nan") else None
    out["qty"] = int(float(out["qty"] or 0))
    out["symbol"] = str(out["symbol"]).upper().strip()
    out["id"] = out["id"] or uuid.uuid4().hex[:8]
    return out


def from_csv_text(text: str) -> list[dict]:
    return [_clean(r) for r in csv.DictReader(io.StringIO(text)) if r.get("symbol")]


def to_csv_text(trades: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS)
    w.writeheader()
    for t in trades:
        w.writerow({k: ("" if t.get(k) is None else t.get(k)) for k in FIELDS})
    return buf.getvalue()


def load(path: Path | None = None) -> list[dict]:
    p = path or journal_path()
    return from_csv_text(p.read_text()) if p.exists() else []


def save(trades: list[dict], path: Path | None = None) -> None:
    p = path or journal_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(to_csv_text(trades))


def new_trade(symbol, buy_date, buy_price, qty, stop=None, target=None, notes=""):
    return _clean({"symbol": symbol, "buy_date": buy_date, "buy_price": buy_price, "qty": qty,
                   "stop": stop, "target": target, "notes": notes})


def status(t: dict, price: float | None) -> dict:
    """Profit/loss after charges and a plain-language status for one trade."""
    qty, buy = t["qty"], t["buy_price"]
    closed = t.get("sell_price") is not None
    now = t["sell_price"] if closed else price
    if now is None or not qty:
        return {"pnl": None, "pnl_pct": None, "status": "No price yet", "closed": closed}
    fees = analysis.charges(buy * qty, now * qty)["total"]
    pnl = (now - buy) * qty - fees
    if closed:
        text = "Closed with a profit" if pnl > 0 else "Closed with a loss"
    elif t.get("stop") and now <= t["stop"]:
        text = "At or below your stop-loss: the plan says sell"
    elif t.get("target") and now >= t["target"]:
        text = "Target reached: consider taking profit"
    elif t.get("stop") and (now - t["stop"]) / now < 0.02:
        text = "Close to your stop-loss"
    else:
        text = "Open, between stop and target"
    return {"pnl": round(pnl, 2), "pnl_pct": round(pnl / (buy * qty) * 100, 2), "fees": fees,
            "status": text, "closed": closed, "price": now}
