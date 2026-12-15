"""One stock: verdict, plan, chart, odds, company and news, in plain language."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard import analysis, data, explain, ui

cfg = ui.settings_sidebar()
demo = ui.demo_mode()
budget, horizon = cfg["budget"], cfg["horizon"]

# ------------------------------- stock picker -------------------------------

if "symbol" not in st.session_state:
    st.session_state.symbol = ui.WATCHLIST[0]


def _pick():
    if st.session_state.get("pick"):
        st.session_state.symbol = st.session_state.pick


top = st.columns([2, 3])
top[0].text_input("Stock symbol (as on NSE)", key="symbol",
                  help="For example BEL, KOTAKBANK, TATAMOTORS, M&M or BAJAJ-AUTO. Add .BO for a BSE code.")
top[1].pills("Quick pick", ui.WATCHLIST + [s for s in st.session_state.get("watchlist_extra", []) if s not in ui.WATCHLIST],
             key="pick", on_change=_pick)

try:
    ysym = data.normalise_symbol(st.session_state.symbol)
except ValueError as e:
    st.error(str(e))
    st.stop()

with st.spinner(f"Loading {ysym}…"):
    try:
        mkt, a, v, price = ui.analyse_symbol(ysym, budget, demo)
    except Exception as e:
        st.error(f"Couldn't load {ysym}: {e}")
        st.info("Check the symbol on nseindia.com, or switch on demo data under Advanced in the sidebar.")
        st.stop()

candles, profile, plan, ind = mkt["candles"], mkt["profile"], a["plan"], a["indicators"]
prev = candles[-2]["close"]
short = ysym.removesuffix(".NS")

# --------------------------------- header -----------------------------------

st.title(f"{profile['name']}")
st.caption(" · ".join(x for x in [short, profile.get("sector"), profile.get("industry"),
                                  ("synthetic demo prices" if demo else "Yahoo Finance prices") + f", {mkt['fetched']}"] if x))

left, right = st.columns([3, 2])
with left:
    ui.verdict_card(v)
with right:
    with st.container(border=True):
        st.metric("Price now", ui.rs(price), ui.pct(price / prev - 1, 2) + " today",
                  help="Last traded price from Yahoo (can lag Groww by a few minutes).")
        c = st.columns(2)
        c[0].metric("Buy around", ui.rs(plan["entry"]),
                    help=f"Buy zone {ui.rs(plan['zone'][0])}–{ui.rs(plan['zone'][1])}: just above a price where the stock bounced before (support).")
        c[1].metric("Shares", f"{plan['qty']}",
                    help=f"Whole shares you can buy with ₹{budget:,.0f} at the buy-zone price.")
        c = st.columns(2)
        c[0].metric("🛑 Stop-loss", ui.rs(stop := plan["stop"]),
                    help="If the price drops here, the idea was wrong: sell to cap the loss. Set it in Groww right after you buy.")
        c[1].metric("🎯 Target", ui.rs(target := plan["target"]),
                    help="The next price where the stock struggled before (resistance), or 2x the risk if there is none.")

entry_mode = st.radio("Plan the trade at", ["the buy zone (limit order)", "today's price (buy now)"], horizontal=True,
                      help="A limit order waits for the price to come down to the buy zone. Buying now uses today's price.")
entry = round(price, 2) if entry_mode.startswith("today") else plan["entry"]
qty = int(budget // entry) if entry > 0 else 0

tab_plan, tab_chart, tab_odds, tab_company, tab_ind = st.tabs(
    ["💰 The trade in rupees", "📈 Chart", "🎲 Odds (1M simulations)", "🏢 Company & news", "📊 Indicators explained"])

# ------------------------------ the trade in ₹ ------------------------------

with tab_plan:
    if entry <= stop:
        st.warning("Today's price is already at or below the stop-loss, so buying now has no sensible stop. Skip this one.")
    elif qty == 0:
        st.warning(f"One share costs more than ₹{budget:,.0f}.")
    else:
        c_tgt = analysis.charges(entry * qty, target * qty)
        c_stp = analysis.charges(entry * qty, stop * qty)
        win = (target - entry) * qty - c_tgt["total"]
        lose = (entry - stop) * qty + c_stp["total"]
        be = entry + c_tgt["total"] / qty
        st.plotly_chart(ui.trade_ladder(stop, entry, be, target, price, lose, win), width="stretch",
                        config={"displayModeBar": False})
        k = st.columns(4)
        k[0].metric("You put in", ui.rs(entry * qty, 0), f"{qty} × {ui.rs(entry)}", delta_color="off")
        k[1].metric("If it hits the target", f"+{ui.rs(win, 0)}", f"{win / (entry * qty) * 100:+.1f}%",
                    help="Profit after all Groww charges if you sell at the target.")
        k[2].metric("If it hits the stop", f"−{ui.rs(lose, 0)}", f"{-lose / (entry * qty) * 100:.1f}%",
                    help="Loss after all Groww charges if you sell at the stop-loss.")
        k[3].metric("Break-even price", ui.rs(be), help="Below this you lose money because of charges, even if the price went up a little.")
        ratio = win / lose
        st.markdown(f"{'🟢' if ratio >= 2 else '🟠'} Risk **{ui.rs(lose, 0)}** to make **{ui.rs(win, 0)}**: "
                    f"**{ratio:.1f}x** {'(good, 2x+)' if ratio >= 2 else '(below the 2x we want)'}")
        st.markdown(f"📲 **In Groww:** Delivery buy {qty} × {short} "
                    f"{'limit ' + ui.rs(entry) if entry_mode.startswith('the buy') else 'at market'} → "
                    f"stop-loss/GTT sell {ui.rs(stop)} → sell {ui.rs(target)}")
        with st.expander("Where these levels come from"):
            st.markdown(
                f"- **Buy zone** starts at {ui.rs(plan['support'])}, the {plan['support_basis']}.\n"
                f"- **Stop-loss** sits half a typical daily move ({ui.rs(plan['atr'])}) under that support, and at least one full daily move under the entry, so normal wiggles don't trigger it.\n"
                f"- **Target** is the {plan['target_basis']}.\n"
                f"- Other supports below: {', '.join(ui.rs(s['price']) for s in plan['supports'][1:4]) or 'none'}. "
                f"Resistances above: {', '.join(ui.rs(r['price']) for r in plan['resistances'][:4]) or 'none'}."
            )
            for n in plan["notes"]:
                st.info(n)
        with st.expander("Groww charges for this trade"):
            st.dataframe(pd.DataFrame([{"Charge": k_, "Amount": ui.rs(v_)} for k_, v_ in c_tgt["parts"].items()]
                                      + [{"Charge": "Total", "Amount": ui.rs(c_tgt["total"])}]),
                         hide_index=True, width="stretch")
            st.caption("Delivery (CNC): brokerage 0.1% per order (min ₹5, max ₹20), STT 0.1% each side, exchange 0.00297%, "
                       "SEBI ₹10/crore, stamp 0.015% on buy, DP ₹20 + GST per sell, GST 18%.")
        if st.button("📒 Add this to My trades", help="Opens My trades with this plan filled in. You can edit before saving."):
            st.session_state.prefill = {"symbol": short, "buy_price": float(entry), "qty": int(qty),
                                        "stop": float(stop), "target": float(target)}
            st.switch_page(st.session_state.pages["trades"])

# ---------------------------------- sim -------------------------------------

result = None
if qty > 0 and entry > stop:
    with st.spinner(f"Simulating {cfg['n_paths']:,} possible futures…"):
        result = ui.run_sim(a["moves"], entry, stop, target, qty, horizon, cfg["n_paths"], cfg["drift"])

# ---------------------------------- chart -----------------------------------

with tab_chart:
    opts = st.columns(3)
    show_avg = opts[0].toggle("Show 50/200-day averages", value=True)
    show_cone = opts[1].toggle("Show where it could go", value=True,
                               help="Shaded band: the middle 50% and 90% of simulated prices over your holding period.")
    candles_on = opts[2].toggle("Candles", value=False, help="Off shows a simple closing-price line.")
    ser = pd.DataFrame(a["series"])
    ser["date"] = pd.to_datetime(ser["date"])
    fig = go.Figure()
    if candles_on:
        fig.add_trace(go.Candlestick(x=ser["date"], open=ser["open"], high=ser["high"], low=ser["low"], close=ser["close"],
                                     name="Price", increasing_line_color="#16a34a", decreasing_line_color="#dc2626"))
    else:
        fig.add_trace(go.Scatter(x=ser["date"], y=ser["close"], name="Closing price", line=dict(color="#0f172a", width=2)))
    if show_avg:
        fig.add_trace(go.Scatter(x=ser["date"], y=ser["sma50"], name="50-day average", line=dict(width=1.3, color="#2563eb")))
        fig.add_trace(go.Scatter(x=ser["date"], y=ser["sma200"], name="200-day average", line=dict(width=1.3, color="#9333ea")))
    x1 = ser["date"].iloc[-1]
    fut = pd.bdate_range(x1 + timedelta(days=1), periods=horizon)
    fig.add_hrect(y0=plan["zone"][0], y1=plan["zone"][1], fillcolor="#16a34a", opacity=0.15, line_width=0,
                  annotation_text="buy zone", annotation_position="top left")
    fig.add_hline(y=stop, line=dict(color="#dc2626", width=2, dash="dash"), annotation_text=f"stop-loss {stop:,.2f}",
                  annotation_position="bottom left")
    fig.add_hline(y=target, line=dict(color="#16a34a", width=2, dash="dash"), annotation_text=f"target {target:,.2f}",
                  annotation_position="top left")
    if show_cone and result:
        cone, fx = result["cone"], [x1] + list(fut)
        band = lambda k_: [entry] + cone[k_]  # noqa: E731
        fig.add_trace(go.Scatter(mode="lines", x=fx, y=band("95"), line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(mode="lines", x=fx, y=band("5"), fill="tonexty", fillcolor="rgba(37,99,235,0.12)",
                                 line=dict(width=0), name="90% of simulations"))
        fig.add_trace(go.Scatter(mode="lines", x=fx, y=band("75"), line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(mode="lines", x=fx, y=band("25"), fill="tonexty", fillcolor="rgba(37,99,235,0.28)",
                                 line=dict(width=0), name="middle 50%"))
    fig.update_layout(height=520, margin=dict(l=10, r=10, t=30, b=10), xaxis_rangeslider_visible=False,
                      legend=dict(orientation="h", y=1.06, x=0), hovermode="x unified",
                      xaxis_range=[x1 - timedelta(days=180), (fut[-1] if len(fut) else x1) + timedelta(days=3)])
    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    st.plotly_chart(fig, width="stretch")
    m = st.columns(4)
    m[0].metric("Last month", ui.pct(ind["ret_1m"]))
    m[1].metric("Last 3 months", ui.pct(ind["ret_3m"]))
    m[2].metric("Last year", ui.pct(ind["ret_1y"]))
    m[3].metric("From 1-year high", f"{(price / ind['high52'] - 1) * 100:.1f}%",
                help=f"The highest price in the last year was {ui.rs(ind['high52'])}; the lowest was {ui.rs(ind['low52'])}.")

# ----------------------------------- odds -----------------------------------

with tab_odds:
    if not result:
        st.info("No simulation: the budget buys no shares, or there's no valid stop-loss below the entry.")
    else:
        st.caption(f"{result['n_paths']:,} simulated futures from {ui.rs(entry)}, up to {horizon} trading days, "
                   f"built from {short}'s real daily moves in the last year.")
        c = st.columns([2, 3])
        with c[0]:
            st.plotly_chart(ui.odds_donut(result["p_target"], result["p_stop"], result["p_time"], horizon),
                            width="stretch", config={"displayModeBar": False})
        p = result["pnl_pct"]
        with c[1]:
            k = st.columns(2)
            k[0].metric("Chance of any profit", f"{result['p_profit'] * 100:.0f}%", help="After charges.")
            k[1].metric("Average days held", f"{result['avg_days_held']:.1f}")
            k = st.columns(2)
            k[0].metric("Typical result", f"{ui.rs(p['25'], 0)} to {ui.rs(p['75'], 0)}", help="The middle half of all simulations.")
            k[1].metric("Average after charges", ui.rs(result["ev"], 0),
                        help="With 'No edge', this is about minus the ₹40 charges by design: the model gives the stock no up or down bias. "
                             "Use the odds and spread; the edge has to come from the setup the verdict checks.")
        h = result["hist"]
        mids = [(h["edges"][i] + h["edges"][i + 1]) / 2 for i in range(len(h["counts"]))]
        hf = go.Figure(go.Bar(x=mids, y=[c_ / result["n_paths"] * 100 for c_ in h["counts"]],
                              marker_color=["#dc2626" if x < 0 else "#16a34a" for x in mids],
                              hovertemplate="₹%{x:.0f}: %{y:.2f}% of simulations<extra></extra>"))
        hf.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Profit or loss after charges (₹)",
                         yaxis_title="% of simulations", bargap=0.05)
        st.plotly_chart(hf, width="stretch")
        st.caption("Red spike = stopped out · green spike = target hit · in between = sold at the end.")
        rows = []
        for d_i in sorted({0, max(horizon // 2 - 1, 0), horizon - 1}):
            rows.append({"By": fut[d_i].strftime("%a %d %b") if len(fut) > d_i else f"day {d_i + 1}",
                         "Low end (1 in 20 below)": ui.rs(result["cone"]["5"][d_i]),
                         "Middle half": f"{ui.rs(result['cone']['25'][d_i])} – {ui.rs(result['cone']['75'][d_i])}",
                         "High end (1 in 20 above)": ui.rs(result["cone"]["95"][d_i])})
        st.markdown("**Where the price could be (ignoring the stop and target)**")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("A model of past swings, not a forecast.")

# ----------------------------- company & news -------------------------------

with tab_company:
    cl, cr = st.columns(2)
    with cl:
        st.subheader("Key numbers")
        if profile["fundamentals"]:
            meaning = {
                "P/E (trailing)": "Years of today's profit you pay for. Compare with similar companies.",
                "Price / book": "Price vs the company's net assets. Banks are often judged on this.",
                "Return on equity": "Profit as a % of shareholders' money. Above 15% is usually good.",
                "Debt / equity": "Borrowing vs own money. Lower is safer (banks work differently).",
                "Dividend yield": "Yearly dividend as a % of the price.",
                "Profit margin": "Profit kept from each ₹100 of sales.",
                "Revenue growth (yoy)": "Sales growth vs a year ago.",
                "Earnings growth (yoy)": "Profit growth vs a year ago.",
                "Beta": "Above 1 swings more than the market, below 1 less.",
            }
            st.dataframe(pd.DataFrame([{"Number": f["metric"], "Value": f["value"], "What it means": meaning.get(f["metric"], "")}
                                       for f in profile["fundamentals"]]), hide_index=True, width="stretch")
        else:
            st.info("No company numbers: Yahoo often blocks this on the hosted app. Run it on your computer to see them.")
    with cr:
        st.subheader("Recent news")
        if mkt["news"]:
            for n in mkt["news"]:
                st.markdown(f"**{str(n.get('date') or '')[:10]}** · [{n['title']}]({n['url']})  \n*{n['source']}*")
            st.caption("Check results dates on nseindia.com before trading.")
        else:
            st.info("No recent news found." if not demo else "No news in demo mode.")

# --------------------------- indicators explained ---------------------------

with tab_ind:
    g = st.columns(2)
    if ind.get("rsi14") is not None:
        g[0].plotly_chart(ui.rsi_gauge(ind["rsi14"]), width="stretch", config={"displayModeBar": False})
    g[1].plotly_chart(ui.trend_bars(price, ind), width="stretch", config={"displayModeBar": False})
    st.dataframe(pd.DataFrame(explain.indicator_rows(price, ind)), hide_index=True, width="stretch")
    st.caption("New to these terms? See 📚 Learn.")
