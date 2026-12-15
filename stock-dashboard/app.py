"""NSE stock planner. Run: streamlit run app.py

Pages: a stock's verdict and plan, a scanner across many stocks, a trade
journal, and a beginner's guide. Analysis only; it places no orders.
"""

import streamlit as st

st.set_page_config(page_title="NSE stock planner", page_icon="📈", layout="wide")

pages = {
    "stock": st.Page("views/stock.py", title="Stock", icon="📈", default=True),
    "scanner": st.Page("views/scanner.py", title="Scanner", icon="🔎"),
    "trades": st.Page("views/trades.py", title="My trades", icon="📒"),
    "learn": st.Page("views/learn.py", title="Learn", icon="📚"),
}
st.session_state.pages = pages
st.navigation(list(pages.values()), position="top").run()
