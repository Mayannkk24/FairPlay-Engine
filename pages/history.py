"""Saved Bills Page — Warm Card-Based History Vault (₹)."""

from __future__ import annotations

import streamlit as st

from main import (
    LANGUAGES,
    clear_all_audits,
    delete_audit_by_id,
    format_currency,
    get_audit_by_id,
    get_audit_history,
    get_vault_stats,
)
from ui_components import esc, get_engine

get_engine()
pages = st.session_state["_pages"]
stats = get_vault_stats()

st.markdown(
    """
    <div class="fp-fade" style="margin-bottom:0.8rem;">
        <h1 style="margin:0; font-size:2rem;">Saved Bills 🗂️</h1>
        <div style="color:#52525B; font-size:0.95rem;">
            Re-open any past bill check instantly (no waiting!) or ask Dost questions about it.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Summary Stats
s1, s2, s3 = st.columns(3, gap="medium")
with s1:
    st.markdown(
        f"""
        <div class="fp-card">
            <div class="fp-kpi-label">Bills Checked</div>
            <div class="fp-kpi-value">{stats['count']}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with s2:
    st.markdown(
        f"""
        <div class="fp-card fp-card-mint">
            <div class="fp-kpi-label">Indian ₹ Savings Spotted</div>
            <div class="fp-kpi-value fp-val-green">{esc(format_currency(stats['inr_savings_high'], 'INR'))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with s3:
    avg_lbl = f"{stats['avg_latency_sec']}s" if stats["count"] else "—"
    st.markdown(
        f"""
        <div class="fp-card">
            <div class="fp-kpi-label">Average Check Speed</div>
            <div class="fp-kpi-value">{avg_lbl}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.write("")
rows = get_audit_history(limit=50)

if not rows:
    st.info("No saved bills yet! Head over to **Check My Bill** to check your first bill.")
    if st.button("🔍 Check My First Bill", type="primary"):
        st.switch_page(pages["check"])
else:
    fc1, fc2 = st.columns([3, 1])
    with fc1:
        query = st.text_input(
            "Search saved bills",
            placeholder="Search Airtel, Electricity, Mumbai, Hospital...",
            label_visibility="collapsed",
        )
    with fc2:
        if st.button("🗑 Clear All Saved", width="stretch"):
            clear_all_audits()
            st.session_state.active_result = None
            st.rerun()

    filtered = rows
    if query.strip():
        q = query.strip().lower()
        filtered = [
            r for r in rows
            if q in f"{r.get('provider_name','')} {r.get('service_type','')} {r.get('user_location','')}".lower()
        ]

    if not filtered:
        st.caption("No saved bills match your search.")

    for r in filtered:
        rid = int(r["id"])
        cur = r.get("currency") or "INR"
        bill_amt = format_currency(float(r.get("total_charge") or 0), cur)
        sav_low = format_currency(float(r.get("estimated_savings_low") or 0), cur)
        sav_high = format_currency(float(r.get("estimated_savings_high") or 0), cur)
        speed = f"{(r.get('latency_ms') or 0) / 1000:.2f}s" if r.get("latency_ms") else "—"
        date_str = str(r.get("timestamp") or "")[:16].replace("T", " ")
        lang_lbl = LANGUAGES.get(r.get("language") or "en", "English")

        with st.container(border=True):
            st.markdown(
                f"""
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem; margin-bottom:0.65rem;">
                    <div>
                        <b style="font-size:1.08rem; color:#18181B;">{esc(r.get('provider_name'))}</b>
                        <span style="font-size:0.84rem; color:#71717A;"> • {esc(r.get('service_type'))} • {esc(r.get('user_location'))}</span>
                        <div style="font-size:0.8rem; color:#71717A; margin-top:0.15rem;">
                            {esc(date_str)} • {esc(lang_lbl)} • Checked in {esc(speed)}
                        </div>
                    </div>
                    <div style="text-align:left;">
                        <div style="font-family:'Bricolage Grotesque',sans-serif; font-size:1.25rem; font-weight:800; color:#18181B;">{esc(bill_amt)}</div>
                        <div style="font-size:0.84rem; font-weight:700; color:#059669;">Save {esc(sav_low)}–{esc(sav_high)}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            ac1, ac2, ac3 = st.columns([1.2, 1.2, 0.8])
            with ac1:
                if st.button("📂 Open Bill", key=f"v_open_{rid}", width="stretch"):
                    loaded = get_audit_by_id(rid)
                    if loaded:
                        st.session_state.active_result = loaded
                        st.switch_page(pages["check"])
            with ac2:
                if st.button("💬 Ask Dost", key=f"v_ask_{rid}", width="stretch"):
                    loaded = get_audit_by_id(rid)
                    if loaded:
                        st.session_state.active_result = loaded
                        st.switch_page(pages["dost"])
            with ac3:
                if st.button("🗑 Delete", key=f"v_del_{rid}", width="stretch"):
                    delete_audit_by_id(rid)
                    if st.session_state.active_result and st.session_state.active_result.audit_id == rid:
                        st.session_state.active_result = None
                    st.rerun()
