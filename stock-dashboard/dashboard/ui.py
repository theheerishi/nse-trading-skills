"""Shared Streamlit helpers: cached loaders, formatting, the verdict card."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import streamlit as st

from . import analysis, data, explain, sim

IST = timezone(timedelta(hours=5, minutes=30))
WATCHLIST = ["BANKINDIA", "KOTAKBANK", "BEL"]
TONE_ICON = {"green": "🟢", "orange": "🟠", "red": "🔴"}


def demo_mode() -> bool:
    return st.session_state.get("demo", os.environ.get("STOCK_DASHBOARD_DEMO") == "1")


def now_ist() -> str:
    return datetime.now(IST).strftime("%d %b %Y, %H:%M IST")


def rs(v, d=2):
    return "—" if v is None else f"₹{v:,.{d}f}"


def pct(v, d=1):
    return "—" if v is None else f"{v * 100:+.{d}f}%"


@st.cache_data(ttl=900, show_spinner=False)
def load_market(yahoo_symbol: str, demo: bool):
    if demo:
        seed = sum(map(ord, yahoo_symbol)) % 97
        return {"candles": data.demo_candles(seed=seed), "profile": {
            "name": f"Demo stock {yahoo_symbol.split('.')[0]} (synthetic prices)", "sector": None, "industry": None,
            "live_price": None, "fundamentals": []}, "news": [], "fetched": now_ist()}
    candles = data.fetch_candles(yahoo_symbol)
    profile = data.fetch_profile(yahoo_symbol)
    news = data.fetch_news(yahoo_symbol, profile["name"])
    return {"candles": candles, "profile": profile, "news": news, "fetched": now_ist()}


@st.cache_data(ttl=900, show_spinner=False)
def load_many(yahoo_symbols: tuple, demo: bool):
    if demo:
        return {s: data.demo_candles(seed=sum(map(ord, s)) % 97) for s in yahoo_symbols}
    return data.fetch_many(list(yahoo_symbols))


@st.cache_data(ttl=900, show_spinner=False)
def run_sim(moves, entry, stop, target, qty, horizon, n_paths, drift):
    return sim.simulate(moves, entry, stop, target, qty, horizon=horizon, n_paths=n_paths, drift=drift)


def settings_sidebar():
    """Trade settings shared by the pages. Returns a dict."""
    with st.sidebar:
        st.subheader("Your settings")
        budget = st.number_input("Money per trade (₹)", min_value=100.0, value=2000.0,
                                 step=500.0, key="budget",
                                 help="How much you'd put into one trade. Charges are about ₹40 a trade, so small amounts need bigger moves.")
        horizon = st.select_slider("How long you'd hold (trading days)", options=[5, 10, 15, 20, 30], value=10,
                                   key="horizon", help="Used by the simulation: how many trading days to look ahead.")
        with st.expander("Advanced"):
            n_paths = st.select_slider("Simulated futures", options=[100_000, 250_000, 500_000, 1_000_000],
                                       value=1_000_000, format_func=lambda n: f"{n:,}", key="n_paths")
            drift_label = st.radio("Trend assumption", ["No edge (honest default)", "Past trend continues"], key="drift",
                                   help="'No edge' removes the stock's average past move, so only its volatility counts. "
                                        "'Past trend continues' assumes last year's rise or fall carries on, which flatters recent winners.")
            st.toggle("Demo data (offline, synthetic prices)", key="demo",
                      value=os.environ.get("STOCK_DASHBOARD_DEMO") == "1")
        st.caption("Analysis only. Nothing here places orders or is investment advice.")
    return {"budget": budget, "horizon": horizon, "n_paths": n_paths,
            "drift": "none" if drift_label.startswith("No") else "historical"}


TONE_HEX = {"green": "#16a34a", "orange": "#ea8a0c", "red": "#dc2626"}


def score_gauge(score: int, out_of: int, tone: str, height: int = 170):
    import plotly.graph_objects as go

    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=score, number={"suffix": f" / {out_of}", "font": {"size": 30}},
        gauge={"axis": {"range": [0, out_of], "dtick": 1}, "bar": {"color": TONE_HEX[tone], "thickness": 0.75},
               "steps": [{"range": [0, out_of], "color": "rgba(148,163,184,0.18)"}]},
        title={"text": "signals in favour", "font": {"size": 13}}))
    fig.update_layout(height=height, margin=dict(l=20, r=20, t=40, b=0))
    return fig


def verdict_card(v: dict, compact: bool = False):
    with st.container(border=True):
        c1, c2 = st.columns([3, 2])
        with c1:
            st.markdown(f"## {TONE_ICON[v['tone']]} {v['label']}")
            st.markdown(f"**{v['headline']}**")
            chips = " ".join([f":green-badge[✓ {g}]" for g in v.get("good", [])]
                             + [f":red-badge[✗ {b}]" for b in v.get("bad", [])])
            st.markdown(chips)
            if not compact:
                st.markdown(f"👉 {v['next_step']}")
        with c2:
            st.plotly_chart(score_gauge(v.get("score", 0), max(v.get("out_of", 4), 1), v["tone"]),
                            width="stretch", config={"displayModeBar": False})


def rsi_gauge(rsi: float):
    import plotly.graph_objects as go

    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=rsi, title={"text": "Momentum (RSI)", "font": {"size": 13}},
        number={"font": {"size": 28}, "valueformat": ".0f"},
        gauge={"axis": {"range": [0, 100], "tickvals": [0, 30, 70, 100]}, "bar": {"color": "#0f172a", "thickness": 0.3},
               "steps": [{"range": [0, 30], "color": "#bfdbfe"}, {"range": [30, 70], "color": "#dcfce7"},
                         {"range": [70, 100], "color": "#fecaca"}]}))
    fig.update_layout(height=200, margin=dict(l=30, r=30, t=50, b=10))
    return fig


def trade_ladder(stop, entry, breakeven, target, price, lose, win):
    """A number line: stop - entry - break-even - target, with rupees at each end."""
    import plotly.graph_objects as go

    fig = go.Figure()
    for x0, x1, col in ((stop, entry, "#fecaca"), (entry, breakeven, "#fde68a"), (breakeven, target, "#bbf7d0")):
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=-0.12, y1=0.12, fillcolor=col, line_width=0)
    pts = [(stop, f"🛑 Stop<br>{rs(stop)}<br><b>−{rs(lose, 0)}</b>", "#dc2626"),
           (entry, f"Buy<br>{rs(entry)}", "#0f172a"),
           (breakeven, f"Break-even<br>{rs(breakeven)}", "#a16207"),
           (target, f"🎯 Target<br>{rs(target)}<br><b>+{rs(win, 0)}</b>", "#16a34a")]
    for i, (x, label, col) in enumerate(pts):
        fig.add_trace(go.Scatter(x=[x], y=[0], mode="markers", marker=dict(size=14, color=col),
                                 hoverinfo="skip", showlegend=False))
        fig.add_annotation(x=x, y=0.2 if i in (0, 3) else -0.2, text=label, showarrow=False,
                           yanchor="bottom" if i in (0, 3) else "top", font=dict(color=col, size=12))
    if stop * 0.9 < price < target * 1.1:
        fig.add_vline(x=price, line=dict(color="#2563eb", dash="dot"), annotation_text="now", annotation_position="top")
    pad = (target - stop) * 0.12
    fig.update_layout(height=230, margin=dict(l=10, r=10, t=20, b=10), xaxis=dict(range=[stop - pad, target + pad], visible=False),
                      yaxis=dict(range=[-1.2, 1.2], visible=False), plot_bgcolor="rgba(0,0,0,0)")
    return fig


def odds_donut(p_target, p_stop, p_time, horizon):
    import plotly.graph_objects as go

    fig = go.Figure(go.Pie(labels=["🎯 Target first", "🛑 Stop first", f"⏳ Neither in {horizon} days"],
                           values=[p_target, p_stop, p_time], hole=0.6, sort=False,
                           marker=dict(colors=["#16a34a", "#dc2626", "#94a3b8"]), textinfo="percent"))
    fig.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10), legend=dict(orientation="h", y=-0.1),
                      annotations=[dict(text=f"<b>{p_target * 100:.0f}%</b><br>win", showarrow=False, font_size=18)])
    return fig


def trend_bars(price, ind):
    """How far the price is above or below each average, as bars."""
    import plotly.graph_objects as go

    rows = [(lbl, (price / ind[k] - 1) * 100) for k, lbl in (("sma20", "20-day avg"), ("sma50", "50-day avg"),
                                                              ("sma200", "200-day avg")) if ind.get(k)]
    fig = go.Figure(go.Bar(x=[r[1] for r in rows], y=[r[0] for r in rows], orientation="h",
                           marker_color=["#16a34a" if r[1] > 0 else "#dc2626" for r in rows],
                           text=[f"{r[1]:+.1f}%" for r in rows], textposition="outside"))
    m = max([abs(r[1]) for r in rows] + [1]) * 1.4
    fig.update_layout(height=180, margin=dict(l=10, r=10, t=30, b=10), xaxis=dict(range=[-m, m], zeroline=True),
                      title=dict(text="Price vs its averages (green = above)", font=dict(size=13)))
    return fig


def analyse_symbol(ysym: str, budget: float, demo: bool):
    mkt = load_market(ysym, demo)
    candles, profile = mkt["candles"], mkt["profile"]
    price = profile.get("live_price") or candles[-1]["close"]
    a = analysis.analyse(candles, price=price, budget=budget)
    v = explain.verdict(price, a["indicators"], a["plan"], budget)
    return mkt, a, v, price
