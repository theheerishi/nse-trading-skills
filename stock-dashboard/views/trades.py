"""My trades: a simple journal with live profit after charges."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard import data, trades, ui

cfg = ui.settings_sidebar()
demo = ui.demo_mode()

st.title("📒 My trades")
st.caption(f"Saved on this computer in {trades.journal_path()}. On the hosted app, download a backup: it resets on restart.")

if "journal" not in st.session_state:
    st.session_state.journal = trades.load()
journal = st.session_state.journal


def persist():
    try:
        trades.save(st.session_state.journal)
    except OSError as e:
        st.warning(f"Couldn't save to disk ({e}). Use Download to keep a copy.")


pre = st.session_state.pop("prefill", None)
with st.expander("➕ Add a trade", expanded=bool(pre)):
    with st.form("add", clear_on_submit=True):
        c = st.columns(3)
        sym = c[0].text_input("Symbol", value=(pre or {}).get("symbol", ""))
        bdate = c[1].date_input("Buy date", value=date.today())
        qty = c[2].number_input("Shares", min_value=1, value=int((pre or {}).get("qty", 1)), step=1)
        c = st.columns(3)
        bprice = c[0].number_input("Buy price (₹)", min_value=0.01, value=float((pre or {}).get("buy_price", 100.0)), format="%.2f")
        stop = c[1].number_input("Stop-loss (₹)", min_value=0.0, value=float((pre or {}).get("stop", 0.0)), format="%.2f")
        target = c[2].number_input("Target (₹)", min_value=0.0, value=float((pre or {}).get("target", 0.0)), format="%.2f")
        notes = st.text_input("Why I took it (optional)")
        if st.form_submit_button("Save trade", type="primary"):
            try:
                data.normalise_symbol(sym)
                st.session_state.journal.append(trades.new_trade(sym, bdate.isoformat(), bprice, qty,
                                                                 stop or None, target or None, notes))
                persist()
                st.success(f"Saved {sym.upper()}.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

open_t = [t for t in journal if t.get("sell_price") is None]
closed_t = [t for t in journal if t.get("sell_price") is not None]

prices = {}
if open_t:
    ysyms = tuple(sorted({data.normalise_symbol(t["symbol"]) for t in open_t}))
    try:
        got = ui.load_many(ysyms, demo)
        prices = {s.removesuffix(".NS"): (got.get(s) or [{}])[-1].get("close") for s in ysyms}
    except Exception as e:
        st.warning(f"Couldn't load live prices: {e}")

stats = [(t, trades.status(t, prices.get(t["symbol"]))) for t in journal]
open_pnl = sum(s["pnl"] or 0 for t, s in stats if not s["closed"])
closed_pnl = sum(s["pnl"] or 0 for t, s in stats if s["closed"])
wins = sum(1 for t, s in stats if s["closed"] and (s["pnl"] or 0) > 0)
k = st.columns(4)
k[0].metric("Open trades", len(open_t))
k[1].metric("Open profit/loss", ui.rs(open_pnl, 0), help="If you sold everything now, after charges.")
k[2].metric("Booked profit/loss", ui.rs(closed_pnl, 0), help="From closed trades, after charges.")
k[3].metric("Win rate", f"{wins / len(closed_t) * 100:.0f}%" if closed_t else "—", help="Closed trades that made money.")

if not journal:
    st.info("No trades yet. Add one above, or open a stock and press 'Add this to My trades'.")
else:
    if open_t:
        st.subheader("Open")
        for t, s in stats:
            if s["closed"]:
                continue
            with st.container(border=True):
                c = st.columns([2, 2, 3, 2])
                c[0].markdown(f"**{t['symbol']}**  \n{t['qty']} × {ui.rs(t['buy_price'])}")
                pnl = s["pnl"]
                c[1].metric("Now", ui.rs(s.get("price")), None if pnl is None else f"{ui.rs(pnl, 0)} ({s['pnl_pct']:+.1f}%)")
                if t.get("stop") and t.get("target") and s.get("price"):
                    lo, hi, now = t["stop"], t["target"], s["price"]
                    fig = go.Figure()
                    fig.add_shape(type="rect", x0=lo, x1=t["buy_price"], y0=0, y1=1, fillcolor="#fecaca", line_width=0)
                    fig.add_shape(type="rect", x0=t["buy_price"], x1=hi, y0=0, y1=1, fillcolor="#bbf7d0", line_width=0)
                    fig.add_trace(go.Scatter(x=[min(max(now, lo), hi)], y=[0.5], mode="markers+text", text=["now"],
                                             textposition="top center", marker=dict(size=14, color="#0f172a"), showlegend=False))
                    fig.update_layout(height=70, margin=dict(l=0, r=0, t=0, b=0), xaxis=dict(range=[lo, hi], showgrid=False,
                                      tickvals=[lo, t["buy_price"], hi], ticktext=["stop", "buy", "target"]),
                                      yaxis=dict(visible=False, range=[0, 1.6]))
                    c[2].plotly_chart(fig, width="stretch", config={"displayModeBar": False}, key=f"bar_{t['id']}")
                icon = "🛑" if "stop" in s["status"] else "🎯" if "Target" in s["status"] else "⚠️" if "Close" in s["status"] else "⏳"
                c[3].markdown(f"{icon} {s['status']}")
                with c[3].popover("Close trade"):
                    sp = st.number_input("Sell price", min_value=0.01, value=float(s.get("price") or t["buy_price"]),
                                         key=f"sp_{t['id']}", format="%.2f")
                    sd = st.date_input("Sell date", value=date.today(), key=f"sd_{t['id']}")
                    if st.button("Save", key=f"close_{t['id']}"):
                        t["sell_price"], t["sell_date"] = sp, sd.isoformat()
                        persist()
                        st.rerun()
    if closed_t:
        st.subheader("Closed")
        cdf = pd.DataFrame([{"Stock": t["symbol"], "Bought": t["buy_date"], "Sold": t["sell_date"], "Shares": t["qty"],
                             "Buy ₹": t["buy_price"], "Sell ₹": t["sell_price"], "Profit after charges ₹": s["pnl"]}
                            for t, s in stats if s["closed"]])
        st.dataframe(cdf, hide_index=True, width="stretch",
                     column_config={"Profit after charges ₹": st.column_config.NumberColumn(format="₹%.0f")})
        fig = go.Figure(go.Bar(x=cdf["Stock"] + " " + cdf["Sold"].astype(str), y=cdf["Profit after charges ₹"],
                               marker_color=["#16a34a" if v > 0 else "#dc2626" for v in cdf["Profit after charges ₹"]]))
        fig.update_layout(height=240, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="₹ after charges")
        st.plotly_chart(fig, width="stretch")

st.divider()
c = st.columns(3)
c[0].download_button("⬇️ Download journal (CSV)", trades.to_csv_text(journal), "trades.csv", "text/csv")
up = c[1].file_uploader("Upload a journal CSV", type="csv", label_visibility="collapsed")
if up is not None and c[1].button("Replace with uploaded file"):
    st.session_state.journal = trades.from_csv_text(up.getvalue().decode())
    persist()
    st.rerun()
if journal and c[2].button("🗑️ Delete all trades"):
    st.session_state.confirm_wipe = True
if st.session_state.get("confirm_wipe"):
    st.warning("Delete every trade in this journal? This can't be undone (download a copy first).")
    if st.button("Yes, delete all"):
        st.session_state.journal = []
        persist()
        st.session_state.confirm_wipe = False
        st.rerun()
