"""Beginner's guide: the terms, in a line each, with tiny pictures."""

from __future__ import annotations

import streamlit as st

from dashboard import explain, ui

ui.settings_sidebar()

st.title("📚 Learn")

st.subheader("How to read a stock page in 30 seconds")
c = st.columns(4)
for col, (icon, title, body) in zip(c, [
    ("🟢🟠🔴", "1. The verdict", "Green = price is at a good buying spot. Orange = wait. Red = avoid."),
    ("📏", "2. The ladder", "Where you buy, where you'd cut the loss, and where you'd take profit."),
    ("🍩", "3. The odds", "Out of a million simulated futures, how often the target came before the stop."),
    ("📰", "4. The news", "Check nothing big is coming, like results day."),
]):
    with col.container(border=True):
        st.markdown(f"### {icon}")
        st.markdown(f"**{title}**")
        st.caption(body)

st.subheader("Small trades and charges")
st.markdown("Groww charges about **₹40** to buy and later sell ₹2,000 of shares (about 2%). "
            "So the stock must rise ~2% before you make anything.")
st.progress(0.02 / 0.10, text="₹40 of a ₹200 (10%) hoped-for gain goes to charges")

st.subheader("Words you'll see")
for i in range(0, len(explain.GLOSSARY), 2):
    cols = st.columns(2)
    for col, (term, meaning) in zip(cols, explain.GLOSSARY[i:i + 2]):
        with col.container(border=True):
            st.markdown(f"**{term}**")
            st.caption(meaning)

st.info("This app is for learning and planning. It doesn't place orders and isn't investment advice.")
