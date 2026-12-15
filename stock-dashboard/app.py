"""NSE stock planner: price history, levels, a buy plan, news, fundamentals
and a million simulated scenarios for any NSE symbol.

Run locally:   pip install -r requirements.txt && streamlit run app.py
Analysis only. It places no orders and is not investment advice.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard import analysis, data, sim

st.set_page_config(page_title="NSE stock planner", page_icon="📈", layout="wide")

WATCHLIST = ["BANKINDIA", "KOTAKBANK", "BEL"]
IST = timezone(timedelta(hours=5, minutes=30))


# ------------------------------ cached loaders ------------------------------

@st.cache_data(ttl=900, show_spinner=False)
def load_market(yahoo_symbol: str, demo: bool):
    if demo:
        return {"candles": data.demo_candles(), "profile": {
            "name": "Demo stock (synthetic prices)", "sector": None, "industry": None,
            "live_price": None, "fundamentals": []}, "news": [],
            "fetched": datetime.now(IST).strftime("%d %b %Y, %H:%M IST")}
    candles = data.fetch_candles(yahoo_symbol)
    profile = data.fetch_profile(yahoo_symbol)
    news = data.fetch_news(yahoo_symbol, profile["name"])
    return {"candles": candles, "profile": profile, "news": news,
            "fetched": datetime.now(IST).strftime("%d %b %Y, %H:%M IST")}


@st.cache_data(ttl=900, show_spinner=False)
def run_sim(moves, entry, stop, target, qty, horizon, n_paths, drift):
    return sim.simulate(moves, entry, stop, target, qty, horizon=horizon, n_paths=n_paths, drift=drift)


def rs(v, d=2):
    return "—" if v is None else f"₹{v:,.{d}f}"


def pct(v, d=1):
    return "—" if v is None else f"{v * 100:+.{d}f}%"


# --------------------------------- sidebar ----------------------------------

if "symbol" not in st.session_state:
    st.session_state.symbol = WATCHLIST[0]

with st.sidebar:
    st.header("Stock")
    def _pick():
        if st.session_state.pick:
            st.session_state.symbol = st.session_state.pick

    st.pills("Watchlist", WATCHLIST, key="pick", on_change=_pick)
    st.text_input("Any NSE symbol", key="symbol", help="As on NSE, e.g. TATAMOTORS, M&M, BAJAJ-AUTO. Add .BO for BSE.")
    st.header("Trade settings")
    budget = st.number_input("Budget (₹)", min_value=100.0, value=2000.0, step=500.0)
    entry_mode = st.radio("Entry", ["Buy zone (limit order)", "Current price (buy now)"])
    horizon = st.select_slider("Holding period (trading days)", options=[5, 10, 15, 20, 30], value=10)
    n_paths = st.select_slider("Simulated scenarios", options=[100_000, 250_000, 500_000, 1_000_000], value=1_000_000,
                               format_func=lambda n: f"{n:,}")
    drift_label = st.radio("Trend assumption", ["No edge (drift removed)", "Past trend continues"],
                           help="'No edge' takes out the stock's average daily move, so only its volatility drives the "
                                "scenarios. 'Past trend continues' keeps it, which flatters stocks that rose recently.")
    demo = st.toggle("Demo data (offline, synthetic)", value=os.environ.get("STOCK_DASHBOARD_DEMO") == "1")
    st.caption("Analysis only: nothing here places orders.")

# ---------------------------------- data ------------------------------------

try:
    ysym = data.normalise_symbol(st.session_state.symbol)
except ValueError as e:
    st.error(str(e))
    st.stop()

with st.spinner(f"Loading {ysym} from Yahoo Finance…"):
    try:
        mkt = load_market(ysym, demo)
    except Exception as e:  # network, unknown symbol, Yahoo refusing
        st.error(f"Couldn't load {ysym}: {e}")
        st.info("Check the symbol on nseindia.com, or switch on demo data to try the app offline.")
        st.stop()

candles, profile = mkt["candles"], mkt["profile"]
last_close = candles[-1]["close"]
price = profile.get("live_price") or last_close
try:
    a = analysis.analyse(candles, price=price, budget=budget)
except ValueError as e:
    st.error(str(e))
    st.stop()
plan, ind = a["plan"], a["indicators"]
entry = round(price, 2) if entry_mode.startswith("Current") else plan["entry"]
stop, target = plan["stop"], plan["target"]
qty = int(budget // entry) if entry > 0 else 0
if entry <= stop:
    st.warning("Price is already at or below the plan's stop, so a fresh entry here has no valid stop. "
               "The plan below is shown for reference only.")

# --------------------------------- header -----------------------------------

prev = candles[-2]["close"]
st.title(f"{profile['name']}  ·  {ysym.removesuffix('.NS')}")
trend_up = ind["sma50"] and ind["sma200"] and price > ind["sma50"] > ind["sma200"]
trend_txt = ("in an uptrend (above its 50- and 200-day averages)" if trend_up else
             "below its 200-day average (downtrend)" if ind["sma200"] and price < ind["sma200"] else
             "between its 50- and 200-day averages (no clear trend)")
rsi_v = ind["rsi14"]
st.markdown(
    f"**{rs(price)}** ({pct(price / prev - 1, 2)} today). The stock is {trend_txt}; RSI(14) is "
    f"{rsi_v:.0f}{' (overbought)' if rsi_v and rsi_v > 70 else ' (oversold)' if rsi_v and rsi_v < 30 else ''}. "
    f"A typical day moves about {rs(ind['atr14'])} ({ind['atr14'] / price * 100:.1f}%)."
    + ("  \n*Demo data: these are synthetic prices, not a real stock.*" if demo else "")
)
st.caption(f"Prices: {'synthetic demo data' if demo else 'Yahoo Finance (daily, split-adjusted)'}, loaded {mkt['fetched']}. "
           f"Sector: {profile.get('sector') or '—'} / {profile.get('industry') or '—'}.")

m = st.columns(6)
m[0].metric("1 month", pct(ind["ret_1m"]))
m[1].metric("3 months", pct(ind["ret_3m"]))
m[2].metric("1 year", pct(ind["ret_1y"]))
m[3].metric("52-week high", rs(ind["high52"]), f"{(price / ind['high52'] - 1) * 100:.1f}% away", delta_color="off")
m[4].metric("52-week low", rs(ind["low52"]), f"{(price / ind['low52'] - 1) * 100:+.1f}%", delta_color="off")
m[5].metric("Volume vs 20-day avg", f"{ind['volume_vs_20d']:.2f}x" if ind["volume_vs_20d"] else "—")

# ------------------------------- simulation ---------------------------------

drift = "none" if drift_label.startswith("No") else "historical"
result = None
if qty > 0 and entry > stop:
    with st.spinner(f"Running {n_paths:,} scenarios…"):
        result = run_sim(a["moves"], entry, stop, target, qty, horizon, n_paths, drift)

# ---------------------------------- chart -----------------------------------

ser = pd.DataFrame(a["series"])
ser["date"] = pd.to_datetime(ser["date"])
fig = go.Figure()
fig.add_trace(go.Candlestick(x=ser["date"], open=ser["open"], high=ser["high"], low=ser["low"], close=ser["close"],
                             name="Price", increasing_line_color="#16a34a", decreasing_line_color="#dc2626"))
fig.add_trace(go.Scatter(x=ser["date"], y=ser["sma50"], name="50-day avg", line=dict(width=1.4, color="#2563eb")))
fig.add_trace(go.Scatter(x=ser["date"], y=ser["sma200"], name="200-day avg", line=dict(width=1.4, color="#9333ea")))
x0, x1 = ser["date"].iloc[0], ser["date"].iloc[-1]
fut = pd.bdate_range(x1 + timedelta(days=1), periods=horizon)
xr = fut[-1] if len(fut) else x1
for lv in plan["supports"][:3]:
    fig.add_hline(y=lv["price"], line=dict(color="#16a34a", width=1, dash="dot"), opacity=0.6,
                  annotation_text=f"support {lv['price']:.2f}", annotation_position="bottom left")
for lv in plan["resistances"][:3]:
    fig.add_hline(y=lv["price"], line=dict(color="#dc2626", width=1, dash="dot"), opacity=0.6,
                  annotation_text=f"resistance {lv['price']:.2f}", annotation_position="top left")
fig.add_hrect(y0=plan["zone"][0], y1=plan["zone"][1], fillcolor="#16a34a", opacity=0.12, line_width=0,
              annotation_text="buy zone", annotation_position="right")
fig.add_hline(y=stop, line=dict(color="#dc2626", width=2), annotation_text=f"stop {stop:.2f}",
              annotation_position="bottom right")
fig.add_hline(y=target, line=dict(color="#16a34a", width=2), annotation_text=f"target {target:.2f}",
              annotation_position="top right")
if result:
    cone = result["cone"]
    fx = [x1] + list(fut)
    band = lambda k: [entry] + cone[k]
    fig.add_trace(go.Scatter(mode="lines", x=fx, y=band("95"), line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(mode="lines", x=fx, y=band("5"), fill="tonexty", fillcolor="rgba(37,99,235,0.12)", line=dict(width=0),
                             name="5–95% of scenarios"))
    fig.add_trace(go.Scatter(mode="lines", x=fx, y=band("75"), line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(mode="lines", x=fx, y=band("25"), fill="tonexty", fillcolor="rgba(37,99,235,0.25)", line=dict(width=0),
                             name="25–75% of scenarios"))
    fig.add_trace(go.Scatter(mode="lines", x=fx, y=band("50"), line=dict(color="#2563eb", dash="dash"), name="median scenario"))
fig.update_layout(height=560, margin=dict(l=10, r=10, t=30, b=10), xaxis_rangeslider_visible=False,
                  legend=dict(orientation="h", y=1.04, x=0), hovermode="x unified",
                  xaxis_range=[x1 - timedelta(days=180), xr + timedelta(days=3)])
fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
st.subheader("Price, levels and where it could go")
st.plotly_chart(fig, width="stretch")
st.caption("Drag the chart to see up to a year back. The shaded cone starts at the entry price and shows the spread "
           "of simulated prices with no stop or target, so it shows how far this stock's own volatility can carry it. "
           "It is not a forecast.")

# --------------------------------- plan + sim -------------------------------

left, right = st.columns(2)
with left:
    st.subheader("Buy plan")
    rr_txt = "—"
    if entry > stop and qty:
        net_reward = (target - entry) * qty - analysis.charges(entry * qty, target * qty)["total"]
        net_risk = (entry - stop) * qty + analysis.charges(entry * qty, stop * qty)["total"]
        rr_txt = f"{(target - entry) / (entry - stop):.2f} : 1 on price, {net_reward / net_risk:.2f} : 1 after charges"
    st.markdown(
        f"- **Buy zone:** {rs(plan['zone'][0])} to {rs(plan['zone'][1])}, from the {plan['support_basis']}.\n"
        f"- **Entry used:** {rs(entry)}{' (current price)' if entry_mode.startswith('Current') else ''}\n"
        f"- **Stop-loss:** {rs(stop)} (below support with a ½ ATR buffer, at least 1 ATR from entry)\n"
        f"- **Target:** {rs(target)}, {plan['target_basis']}\n"
        f"- **Reward : risk:** {rr_txt}"
    )
    if qty:
        c_tgt = analysis.charges(entry * qty, target * qty)
        c_stp = analysis.charges(entry * qty, stop * qty)
        st.markdown(
            f"With **₹{budget:,.0f}**: buy **{qty} share{'s' if qty > 1 else ''}** for {rs(entry * qty)}. "
            f"At the target you'd make **{rs((target - entry) * qty - c_tgt['total'])}**, at the stop you'd lose "
            f"**{rs((entry - stop) * qty + c_stp['total'])}** ({((entry - stop) * qty + c_stp['total']) / budget * 100:.1f}% "
            f"of the budget). Round-trip charges are about **{rs(c_tgt['total'])}**, so the price must reach "
            f"**{rs(entry + c_tgt['total'] / qty)}** just to break even."
        )
    else:
        st.warning(f"One share costs more than ₹{budget:,.0f}, so the budget buys nothing.")
    st.markdown("**Setup checklist** (for the buy-zone entry)")
    for chk in plan["checks"]:
        st.markdown(f"{'✅' if chk['ok'] else '❌'} {chk['label']}")
    for n in plan["notes"]:
        st.info(n)

with right:
    st.subheader(f"{n_paths:,} simulated scenarios")
    if result:
        c = st.columns(3)
        c[0].metric("Hit target first", f"{result['p_target'] * 100:.1f}%")
        c[1].metric("Hit stop first", f"{result['p_stop'] * 100:.1f}%")
        c[2].metric(f"Neither in {horizon} days", f"{result['p_time'] * 100:.1f}%")
        c = st.columns(3)
        ev = result["ev"]
        c[0].metric("Average net result", rs(ev), delta="positive" if ev > 0 else "negative",
                    delta_color="normal" if ev > 0 else "inverse")
        c[1].metric("Chance of any profit", f"{result['p_profit'] * 100:.1f}%")
        c[2].metric("Average days held", f"{result['avg_days_held']:.1f}")
        h = result["hist"]
        mids = [(h["edges"][i] + h["edges"][i + 1]) / 2 for i in range(len(h["counts"]))]
        hf = go.Figure(go.Bar(x=mids, y=[c / result["n_paths"] * 100 for c in h["counts"]],
                              marker_color=["#dc2626" if x < 0 else "#16a34a" for x in mids],
                              hovertemplate="₹%{x:.0f}: %{y:.2f}% of scenarios<extra></extra>"))
        hf.add_vline(x=ev, line=dict(dash="dash"), annotation_text=f"average {rs(ev, 0)}")
        hf.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Profit / loss after charges (₹)",
                         yaxis_title="% of scenarios", bargap=0.05)
        st.plotly_chart(hf, width="stretch")
        p = result["pnl_pct"]
        st.caption(f"Half of the scenarios end between {rs(p['25'], 0)} and {rs(p['75'], 0)}; 9 in 10 end between "
                   f"{rs(p['5'], 0)} and {rs(p['95'], 0)}. Each scenario replays random real trading days from the "
                   f"last year of this stock, assumes the order fills at the entry, and checks the stop before the "
                   f"target on a day that touches both. "
                   + ("The stock's average daily move is removed, so the model assumes no edge."
                      if drift == "none" else "The past year's average daily move is kept in every scenario."))
    else:
        st.info("No simulation: the budget buys no shares or the entry is not above the stop.")

# ----------------------------- scenario ranges ------------------------------

if result:
    st.subheader(f"Price ranges over the next {horizon} trading days")
    rows = []
    for d_i in sorted({0, horizon // 2 - 1, horizon - 1}):
        day = fut[d_i].strftime("%a %d %b") if len(fut) > d_i else f"day {d_i + 1}"
        rows.append({"By": day} | {f"{k}th pct": rs(result["cone"][k][d_i]) for k in ["5", "25", "50", "75", "95"]})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption("Read a row as: in the simulation, 90% of paths closed between the 5th and 95th percentile prices "
               "on that day. Real moves can be bigger, for example on results or news.")

# ------------------------ indicators + fundamentals -------------------------

l2, r2 = st.columns(2)
with l2:
    st.subheader("Indicators")
    st.dataframe(pd.DataFrame([
        {"Indicator": "Last close", "Value": rs(last_close)},
        {"Indicator": "20-day average", "Value": rs(ind["sma20"])},
        {"Indicator": "50-day average", "Value": rs(ind["sma50"])},
        {"Indicator": "200-day average", "Value": rs(ind["sma200"])},
        {"Indicator": "RSI (14)", "Value": f"{ind['rsi14']:.1f}" if ind["rsi14"] else "—"},
        {"Indicator": "MACD histogram", "Value": f"{ind['macd_hist']:+.2f}" if ind["macd_hist"] is not None else "—"},
        {"Indicator": "ATR (14), typical daily range", "Value": rs(ind["atr14"])},
    ]), hide_index=True, width="stretch")
with r2:
    st.subheader("Fundamentals")
    if profile["fundamentals"]:
        st.dataframe(pd.DataFrame(profile["fundamentals"]).rename(columns={"metric": "Metric", "value": "Value"}),
                     hide_index=True, width="stretch")
        st.caption("From Yahoo Finance. Banks often have no debt/equity or margin figures there.")
    else:
        st.info("No fundamentals available for this symbol from Yahoo Finance.")

# ----------------------------------- news -----------------------------------

st.subheader("Recent news")
if mkt["news"]:
    for n in mkt["news"]:
        when = str(n.get("date") or "")[:10]
        st.markdown(f"- {when} · [{n['title']}]({n['url']}) · *{n['source']}*")
    st.caption("Headlines from Yahoo Finance and Google News. Check results dates and corporate actions on NSE before trading.")
else:
    st.info("No news found." if not demo else "No news in demo mode.")

# -------------------------------- charges -----------------------------------

with st.expander("Groww charges for this trade"):
    if qty:
        c_tgt = analysis.charges(entry * qty, target * qty)
        st.dataframe(pd.DataFrame([{"Charge": k, "If sold at target": rs(v)} for k, v in c_tgt["parts"].items()]
                                  + [{"Charge": "Total", "If sold at target": rs(c_tgt["total"])}]),
                     hide_index=True, width="stretch")
    st.caption("Delivery (CNC) rates: brokerage 0.1% per order, min ₹5, max ₹20; STT 0.1% each side; "
               "NSE 0.00297%; SEBI ₹10/crore; stamp 0.015% on buy; DP ₹20 + GST per sell; GST 18%. "
               "On ₹2,000 the round trip costs about ₹40, roughly 2%, so small trades need a bigger move to pay.")

with st.expander("How this works and its limits"):
    st.markdown(
        "- **Levels**: swing highs and lows (5 days either side) over the last year, merged when within 1.5%.\n"
        "- **Buy zone**: nearest support to half an ATR above it. **Stop**: half an ATR under support, and never "
        "closer than one ATR to the entry. **Target**: the first resistance that pays at least 2x the risk, else "
        "a 2R measured target. These follow the repo's stop-loss, risk-reward and position-sizing skills.\n"
        "- **Scenarios**: a bootstrap of the last year's real daily moves (open, high, low, close), run "
        f"{n_paths:,} times on the server with numpy. It captures this stock's volatility and gaps, but not "
        "results days, news, sector moves or a market crash beyond what the last year held.\n"
        "- **Not advice**: the plan and the odds are a model of possibilities, not a prediction. "
        "Nothing here places orders."
    )
st.caption(f"Data loaded {mkt['fetched']}. Today: {date.today():%d %b %Y}.")
