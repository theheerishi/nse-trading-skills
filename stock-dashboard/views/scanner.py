"""Scan a watchlist: a verdict for every stock at once, and compare a few."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard import analysis, data, explain, ui

cfg = ui.settings_sidebar()
demo = ui.demo_mode()

st.title("🔎 Scanner")
st.caption("Every stock in your list, checked the same way. Tick a row to open it.")

if "scan_list" not in st.session_state:
    st.session_state.scan_list = ", ".join(ui.WATCHLIST + ["SBIN", "ICICIBANK", "TATAPOWER", "HAL", "NTPC", "ITC"])

c = st.columns([4, 1, 1])
c[0].text_area("Stocks to scan (comma separated)", key="scan_list", height=80)
if c[1].button("Load 50 popular", help="Large, liquid NSE stocks across sectors."):
    st.session_state.scan_list = ", ".join(data.POPULAR)
    st.rerun()
go_btn = c[2].button("Scan", type="primary")

symbols = []
for raw in st.session_state.scan_list.replace("\n", ",").split(","):
    if raw.strip():
        try:
            symbols.append(data.normalise_symbol(raw))
        except ValueError:
            st.warning(f"Skipped '{raw.strip()}': not a valid symbol.")
symbols = list(dict.fromkeys(symbols))[:80]

if go_btn or "scan_rows" not in st.session_state or st.session_state.get("scan_key") != (tuple(symbols), cfg["budget"], demo):
    if not go_btn and "scan_rows" not in st.session_state and len(symbols) > 12:
        st.info("Press Scan to check these stocks.")
        st.stop()
    with st.spinner(f"Checking {len(symbols)} stocks…"):
        candles_by = ui.load_many(tuple(symbols), demo)
        rows, series = [], {}
        prog = st.progress(0.0)
        for i, s in enumerate(symbols):
            prog.progress((i + 1) / len(symbols))
            cs = candles_by.get(s) or []
            if len(cs) < 60:
                rows.append({"Stock": s.removesuffix(".NS"), "Verdict": "⚪ No data", "order": 9})
                continue
            price = cs[-1]["close"]
            a = analysis.analyse(cs, price=price, budget=cfg["budget"])
            p, ind = a["plan"], a["indicators"]
            v = explain.verdict(price, ind, p, cfg["budget"])
            odds = None
            if p["qty"] and p["entry"] > p["stop"]:
                r = ui.run_sim(a["moves"], p["entry"], p["stop"], p["target"], p["qty"], cfg["horizon"], 50_000, cfg["drift"])
                odds = r["p_target"]
            rows.append({
                "Stock": s.removesuffix(".NS"),
                "Verdict": f"{ui.TONE_ICON[v['tone']]} {v['label']}",
                "Signals": v["score"], "out_of": v["out_of"],
                "Price": price,
                "1 month %": (ind["ret_1m"] or 0) * 100,
                "RSI": ind["rsi14"],
                "Buy zone from": p["zone"][0],
                "Above zone %": (price / p["entry"] - 1) * 100,
                "Target odds %": None if odds is None else odds * 100,
                "order": {"green": 0, "orange": 1, "red": 2}[v["tone"]],
            })
            series[s.removesuffix(".NS")] = [(c_["date"], c_["close"]) for c_ in cs[-250:]]
        prog.empty()
    st.session_state.scan_rows, st.session_state.scan_series = rows, series
    st.session_state.scan_key = (tuple(symbols), cfg["budget"], demo)

rows, series = st.session_state.scan_rows, st.session_state.scan_series
df = pd.DataFrame(rows).sort_values(["order", "Signals"], ascending=[True, False])

counts = df["Verdict"].value_counts()
k = st.columns(3)
k[0].metric("🟢 Buy zone", int(sum(v for n, v in counts.items() if "Buy" in n)))
k[1].metric("🟠 Wait", int(sum(v for n, v in counts.items() if "Wait" in n)))
k[2].metric("🔴 Avoid", int(sum(v for n, v in counts.items() if "Avoid" in n)))

show = df.drop(columns=["order", "out_of"], errors="ignore")
event = st.dataframe(
    show, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
    column_config={
        "Signals": st.column_config.ProgressColumn("Signals in favour", min_value=0, max_value=4, format="%d / 4"),
        "Price": st.column_config.NumberColumn(format="₹%.2f"),
        "1 month %": st.column_config.NumberColumn(format="%+.1f%%"),
        "RSI": st.column_config.ProgressColumn("Momentum (RSI)", min_value=0, max_value=100, format="%.0f"),
        "Buy zone from": st.column_config.NumberColumn(format="₹%.2f"),
        "Above zone %": st.column_config.NumberColumn("How far above buy zone", format="%+.1f%%"),
        "Target odds %": st.column_config.ProgressColumn("Target-first odds", min_value=0, max_value=100, format="%.0f%%"),
    })
sel = event.selection.rows if event and event.selection else []
if sel:
    pick = show.iloc[sel[0]]["Stock"]
    if st.button(f"Open {pick} →", type="primary"):
        st.session_state.symbol = pick
        st.switch_page(st.session_state.pages["stock"])
else:
    st.caption("Select a row to open that stock.")

st.divider()
st.subheader("⚖️ Compare")
names = [r["Stock"] for r in rows if r["Stock"] in series]
chosen = st.multiselect("Pick 2 to 5 stocks", names, default=names[:3], max_selections=5)
if len(chosen) >= 2:
    fig = go.Figure()
    for n in chosen:
        pts = series[n]
        base = pts[0][1]
        fig.add_trace(go.Scatter(x=[p_[0] for p_ in pts], y=[(p_[1] / base - 1) * 100 for p_ in pts], name=n, mode="lines"))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=30, b=10), yaxis_title="% change over the year",
                      hovermode="x unified", legend=dict(orientation="h", y=1.08))
    fig.add_hline(y=0, line=dict(color="#94a3b8", width=1))
    st.plotly_chart(fig, width="stretch")
    sub = df[df["Stock"].isin(chosen)].set_index("Stock")
    bar = px.bar(sub.reset_index(), x="Stock", y="Signals", color="Verdict", text="Verdict",
                 color_discrete_map={f"{ui.TONE_ICON[t]} {l}": ui.TONE_HEX[t] for t, l in
                                     (("green", explain.BUY), ("orange", explain.WAIT), ("red", explain.AVOID))})
    bar.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10), showlegend=False, yaxis_range=[0, 4.5])
    st.plotly_chart(bar, width="stretch")
