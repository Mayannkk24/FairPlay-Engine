"""Home Page — Clean, Warm, Gen-Z India-First Landing."""

from __future__ import annotations

import streamlit as st

from main import SAMPLE_BILLS, format_currency, get_vault_stats
from ui_components import HERO_IMG_PATH, esc, image_to_data_uri

pages = st.session_state["_pages"]
stats = get_vault_stats()
hero_uri = image_to_data_uri(str(HERO_IMG_PATH))

# --- Hero Section ---
left, right = st.columns([1.22, 1], gap="large", vertical_alignment="center")

with left:
    st.markdown(
        """
        <div class="fp-hero-box fp-fade">
            <div class="fp-eyebrow"><span class="fp-live-dot"></span>Built for India • Simple, Fast &amp; in ₹</div>
            <div class="fp-hero-title">Don't pay <span class="fp-hero-accent">extra ₹</span> on unfair bills.</div>
            <p class="fp-hero-sub">
                Snap a photo or upload any WiFi, electricity, mobile, or hospital bill.
                In <b>~5 seconds</b> we show where they overcharged you, explain your
                <b>Indian consumer rights</b> in easy words, and write your exact reply.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    b1, b2, _ = st.columns([1.15, 1.05, 0.45])
    with b1:
        if st.button("🔍 Check My Bill Now", type="primary", width="stretch"):
            st.switch_page(pages["check"])
    with b2:
        if st.button("💬 Ask Dost (AI Help)", width="stretch"):
            st.switch_page(pages["dost"])

    st.write("")
    st.markdown(
        f"""
        <div class="fp-fade-1" style="display:flex; flex-wrap:wrap; gap:1.4rem; font-size:0.88rem; color:#52525B;">
            <span><b>{stats['count']}</b> bills checked</span>
            <span><b>{esc(format_currency(stats['inr_savings_high'], 'INR'))}</b> spotted so far</span>
            <span><b>English • Hinglish • हिंदी</b></span>
        </div>
        """,
        unsafe_allow_html=True,
    )

with right:
    if hero_uri:
        st.markdown(
            f'<div class="fp-fade-1"><img src="{hero_uri}" class="fp-hero-img" alt="Check your bill and save rupees"/></div>',
            unsafe_allow_html=True,
        )

st.write("")
st.write("")

# --- 3 Simple Steps ---
st.markdown("### How it works — 3 easy steps")
s1, s2, s3 = st.columns(3, gap="medium")
steps = [
    ("01", "Upload or snap your bill", "Drop a PDF, phone photo, or paste SMS/bill text. Zero confusing forms.", "fp-card-peach"),
    ("02", "Spot unfair extra ₹", "We highlight double charges, expired offers, above-MRP fees, and hidden add-ons clearly.", "fp-card-butter"),
    ("03", "Copy your reply & save", "Get ready-to-send WhatsApp, Call & Email replies backed by Indian law — plus Dost AI chat.", "fp-card-mint"),
]
for col, (num, title, desc, tone) in zip((s1, s2, s3), steps):
    with col:
        st.markdown(
            f"""
            <div class="fp-card {tone} fp-fade-2">
                <div class="fp-step-num">{num}</div>
                <div class="fp-card-title">{esc(title)}</div>
                <div class="fp-card-text">{esc(desc)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.write("")
st.write("")

# --- 1-Click Indian Sample Bills ---
st.markdown("### Try a real Indian bill in 1 click")
st.caption("No bill handy right now? Tap any example to see how FairPlay finds extra charges.")

dcols = st.columns(4, gap="medium")
for col, (key, meta) in zip(dcols, SAMPLE_BILLS.items()):
    with col:
        st.markdown(
            f"""
            <div class="fp-card fp-fade-3" style="padding:1.05rem; margin-bottom:0.55rem;">
                <div style="font-size:1.55rem; margin-bottom:0.35rem;">{meta['emoji']}</div>
                <div class="fp-card-title" style="font-size:1rem;">{esc(meta['title'])}</div>
                <div style="font-size:0.82rem; color:#71717A; margin-bottom:0.35rem;">{esc(meta['city'])} • {esc(meta['tag'])}</div>
                <div style="font-family:'Bricolage Grotesque',sans-serif; font-size:1.35rem; font-weight:800; color:#18181B;">{esc(meta['amount'])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Check this →", key=f"home_demo_{key}", width="stretch"):
            st.session_state.pending_sample_key = key
            st.switch_page(pages["check"])
