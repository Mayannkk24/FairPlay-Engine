"""FairPlay AI — Clean Top-Header Multi-Page Entrypoint (India-First, INR ₹)."""

from __future__ import annotations

import sys
from functools import wraps

import streamlit as st

# Windows asyncio benign socket patch
if sys.platform == "win32":
    try:
        from asyncio.proactor_events import _ProactorBasePipeTransport

        def _silence_connection_lost(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                try:
                    return func(*args, **kwargs)
                except (ConnectionResetError, AttributeError, OSError):
                    pass

            return wrapper

        _ProactorBasePipeTransport._call_connection_lost = _silence_connection_lost(
            _ProactorBasePipeTransport._call_connection_lost
        )
    except Exception:
        pass

st.set_page_config(
    page_title="FairPlay — Stop Overpaying on Bills (₹)",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

from ui_components import (
    get_engine,
    init_shared_state,
    inject_theme,
    render_footer,
    render_top_navbar,
)

init_shared_state()
inject_theme()
engine = get_engine()

# Hidden native router — our sleek top header controls navigation cleanly
home_page = st.Page("pages/home.py", title="Home", icon="🏠", default=True)
check_page = st.Page("pages/check_bill.py", title="Check Bill", icon="🔍")
dost_page = st.Page("pages/ask_ai.py", title="Ask Dost", icon="💬")
history_page = st.Page("pages/history.py", title="Saved Bills", icon="🗂️")

st.session_state["_pages"] = {
    "home": home_page,
    "check": check_page,
    "dost": dost_page,
    "history": history_page,
}

pg = st.navigation([home_page, check_page, dost_page, history_page], position="hidden")

# Determine active page key for pill highlight
_title_to_key = {
    "Home": "home",
    "Check Bill": "check",
    "Ask Dost": "dost",
    "Saved Bills": "history",
}
active_key = _title_to_key.get(pg.title, "home")

render_top_navbar(engine, active_key)
pg.run()
if active_key != "dost":
    render_footer()
