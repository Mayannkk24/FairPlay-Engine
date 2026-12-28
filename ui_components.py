"""Shared clean, fast, fully responsive design system for FairPlay AI.

Uses deterministic CSS Grid for the top navbar so Desktop, Tablet, and Mobile
NEVER overlap, clip, or hide sibling elements. Zero heavy blur/infinite GPU animations.
"""

from __future__ import annotations

import base64
import html
from pathlib import Path
from typing import Optional

import streamlit as st

from main import (
    LANGUAGES,
    AuditResult,
    FairPlayEngine,
    format_currency,
    init_database,
)

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
HERO_IMG_PATH = ASSETS_DIR / "hero_fairplay.jpg"
SATHI_IMG_PATH = ASSETS_DIR / "sathi_helper.jpg"


@st.cache_resource(show_spinner=False)
def get_engine() -> FairPlayEngine:
    init_database()
    return FairPlayEngine()


@st.cache_data(show_spinner=False)
def image_to_data_uri(path_str: str) -> str:
    p = Path(path_str)
    if not p.exists():
        return ""
    ext = "jpeg" if p.suffix.lower() in (".jpg", ".jpeg") else p.suffix.lstrip(".")
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:image/{ext};base64,{b64}"


def init_shared_state() -> None:
    st.session_state.setdefault("language", "en")
    st.session_state.setdefault("use_web_research", True)
    st.session_state.setdefault("use_cache", True)
    st.session_state.setdefault("active_result", None)
    st.session_state.setdefault("pending_sample_key", None)
    st.session_state.setdefault("dost_messages", [])
    st.session_state.setdefault("dost_pending_prompt", None)
    st.session_state.setdefault("pasted_bill_text", "")


def esc(val: object) -> str:
    return html.escape(str(val or ""))


def sev_badge(severity: str) -> str:
    s = (severity or "medium").lower()
    if "high" in s:
        return '<span class="fp-chip fp-chip-red">High Extra</span>'
    if "low" in s:
        return '<span class="fp-chip fp-chip-green">Easy Fix</span>'
    return '<span class="fp-chip fp-chip-amber">Check This</span>'


def risk_meta(score: int) -> tuple[str, str]:
    if score >= 70:
        return "fp-val-red", "High Overcharge"
    if score >= 40:
        return "fp-val-amber", "Can Negotiate"
    return "fp-val-green", "Looks Fair"


_THEME_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    /* Base typography & lightweight warm background (zero heavy GPU blur/repaint lag) */
    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    }
    h1, h2, h3, .fp-display {
        font-family: 'Bricolage Grotesque', 'Plus Jakarta Sans', sans-serif !important;
        letter-spacing: -0.025em;
        color: #18181B;
    }

    /* Hide Streamlit chrome cleanly */
    [data-testid="stSidebar"],
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="collapsedControl"],
    [data-testid="stHeader"],
    [data-testid="stToolbar"],
    [data-testid="stDecoration"],
    #MainMenu,
    footer {
        display: none !important;
        visibility: hidden !important;
        height: 0 !important;
    }

    /* Ensure html/body/app always fill 100vh in warm cream — zero dark bar below */
    html, body, [data-testid="stAppViewContainer"], .stApp {
        min-height: 100vh !important;
        background-color: #FAF8F5 !important;
    }

    .stApp {
        background-color: #FAF8F5 !important;
        background-image:
            radial-gradient(ellipse at 0% 0%, rgba(254, 215, 170, 0.24), transparent 38%),
            radial-gradient(ellipse at 100% 0%, rgba(167, 243, 208, 0.18), transparent 34%);
        overflow-x: hidden;
    }

    .block-container {
        max-width: 1160px;
        padding: 0.9rem 2rem 2.2rem 2rem !important;
    }

    /* Remove stray margins/transforms on Streamlit markdown & buttons to prevent overlap */
    .stMarkdown { margin-bottom: 0; }
    [data-baseweb="tab-highlight"],
    [data-baseweb="tab-border"] {
        display: none !important;
    }

    /* ==============================================================
       TOP NAVBAR — REFINED EDITORIAL HEADER (HUMAN-CRAFTED FEEL)
       ============================================================== */
    .st-key-fp_navbar {
        background: transparent;
        border: none;
        border-bottom: 1px solid #E7E0D4;
        border-radius: 0;
        padding: 0.35rem 0 0.85rem 0 !important;
        margin-bottom: 2.1rem !important;
        box-shadow: none;
    }

    /* Desktop Grid: 1 clean balanced row */
    .st-key-fp_navbar [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: minmax(150px, 1.55fr) repeat(4, minmax(88px, auto)) minmax(152px, 1.15fr) 56px !important;
        gap: 0.45rem !important;
        align-items: center !important;
        width: 100% !important;
    }
    .st-key-fp_navbar [data-testid="stColumn"] {
        width: 100% !important;
        min-width: 0 !important;
        max-width: none !important;
        flex: none !important;
        position: relative !important;
        padding: 0 !important;
        margin: 0 !important;
        height: auto !important;
        align-self: center !important;
    }
    .st-key-fp_navbar [data-testid="stElementContainer"],
    .st-key-fp_navbar [data-testid="stVerticalBlock"],
    .st-key-fp_navbar [data-testid="stMarkdownContainer"],
    .st-key-fp_navbar .stMarkdown,
    .st-key-fp_navbar [data-testid="stColumn"] > div {
        gap: 0 !important;
        width: 100% !important;
        margin: 0 !important;
        padding: 0 !important;
        height: auto !important;
    }

    .fp-brand {
        font-family: 'Bricolage Grotesque', sans-serif;
        font-size: 1.42rem;
        font-weight: 800;
        color: #18181B;
        line-height: 1.3;
        min-height: 40px;
        display: flex;
        align-items: center;
        gap: 0.4rem;
        white-space: nowrap;
        padding: 0 0.2rem;
        margin: 0;
    }
    .fp-brand-dot { color: #F97316; }

    /* Crisp understated navbar links with warm active highlight */
    .st-key-fp_navbar .stButton > button {
        width: 100% !important;
        border-radius: 999px !important;
        font-size: 0.88rem !important;
        font-weight: 600 !important;
        padding: 0.4rem 0.9rem !important;
        min-height: 38px !important;
        border: 1px solid transparent !important;
        background: transparent !important;
        color: #52525B !important;
        box-shadow: none !important;
        transition: background-color 0.14s ease, color 0.14s ease !important;
        transform: none !important;
        white-space: nowrap !important;
    }
    .st-key-fp_navbar .stButton > button:hover {
        background: #F4EFE6 !important;
        color: #18181B !important;
        border-color: transparent !important;
        transform: none !important;
        box-shadow: none !important;
    }
    .st-key-fp_navbar .stButton > button[kind="primary"] {
        background: #FFF1E6 !important;
        color: #C2410C !important;
        font-weight: 700 !important;
        border: 1px solid #FED7AA !important;
        box-shadow: none !important;
    }
    .st-key-fp_navbar .stButton > button[kind="primary"]:hover {
        background: #FFEDD5 !important;
        color: #9A3412 !important;
    }

    /* Language dropdown & settings button in navbar */
    .st-key-fp_navbar [data-testid="stSelectbox"] {
        margin: 0 !important;
    }
    .st-key-fp_navbar [data-testid="stSelectbox"] > div > div {
        border-radius: 999px !important;
        border: 1px solid #E5DED2 !important;
        background: #FFFFFF !important;
        font-size: 0.84rem !important;
        font-weight: 600 !important;
        min-height: 38px !important;
    }
    .st-key-fp_navbar [data-testid="stPopover"] > button {
        width: 100% !important;
        border-radius: 999px !important;
        min-height: 38px !important;
        border: 1px solid #E5DED2 !important;
        background: #FFFFFF !important;
        font-weight: 700 !important;
        color: #18181B !important;
        padding: 0.3rem 0.45rem !important;
        box-shadow: none !important;
        transform: none !important;
    }
    .st-key-fp_navbar [data-testid="stPopover"] > button:hover {
        background: #FFF7ED !important;
        border-color: #FED7AA !important;
    }

    /* ==============================================================
       GENERAL BUTTONS & INTERACTIONS (NO OVERLAPPING HOVER JUMPS)
       ============================================================== */
    .stButton > button {
        border-radius: 14px;
        font-weight: 700;
        padding: 0.58rem 1.1rem;
        min-height: 44px;
        transition: background-color 0.14s ease, border-color 0.14s ease, box-shadow 0.14s ease;
        border: 1px solid #E7E2D8;
        background: #FFFFFF;
        color: #18181B;
        transform: none;
    }
    .stButton > button:hover {
        border-color: #F97316;
        background: #FFF7ED;
        color: #C2410C;
        box-shadow: 0 4px 12px rgba(249, 115, 22, 0.10);
        transform: none;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #F97316 0%, #EA580C 100%);
        color: #FFFFFF;
        border: none;
        box-shadow: 0 4px 14px rgba(249, 115, 22, 0.24);
    }
    .stButton > button[kind="primary"]:hover {
        background: linear-gradient(135deg, #EA580C 0%, #C2410C 100%);
        color: #FFFFFF;
        box-shadow: 0 6px 18px rgba(249, 115, 22, 0.30);
    }
    .stButton > button:disabled,
    .stButton > button[kind="primary"]:disabled {
        background: #E4E4E7 !important;
        color: #71717A !important;
        box-shadow: none !important;
        border: 1px solid #D4D4D8 !important;
        cursor: not-allowed !important;
    }

    /* Fast subtle entrance animation (runs once, never infinite) */
    @keyframes fpFadeIn {
        from { opacity: 0.01; }
        to { opacity: 1; }
    }
    .fp-fade, .fp-fade-1, .fp-fade-2, .fp-fade-3 {
        animation: fpFadeIn 0.25s ease-out both;
    }

    /* Hero & Illustrations */
    .fp-hero-img {
        width: 100%;
        height: auto;
        display: block;
        border-radius: 24px;
        border: 2px solid #F0E8DA;
        box-shadow: 0 14px 32px rgba(24, 24, 27, 0.07);
        background: #FAF8F5;
    }
    .fp-avatar-ring {
        width: 78px;
        height: 78px;
        flex-shrink: 0;
        border-radius: 999px;
        object-fit: cover;
        border: 3px solid #FFFFFF;
        box-shadow: 0 8px 20px rgba(249, 115, 22, 0.18);
    }
    .fp-live-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 999px;
        background: #10B981;
        margin-right: 6px;
        vertical-align: middle;
    }

    .fp-hero-box { padding: 0.25rem 0; }
    .fp-eyebrow {
        display: inline-flex;
        align-items: center;
        background: #FFF7ED;
        color: #C2410C;
        border: 1px solid #FED7AA;
        border-radius: 999px;
        padding: 0.28rem 0.85rem;
        font-size: 0.8rem;
        font-weight: 700;
        margin-bottom: 0.9rem;
    }
    .fp-hero-title {
        font-family: 'Bricolage Grotesque', sans-serif;
        font-size: clamp(2rem, 4.4vw, 3.05rem);
        font-weight: 800;
        line-height: 1.07;
        color: #18181B;
        margin: 0 0 0.85rem 0;
        letter-spacing: -0.035em;
    }
    .fp-hero-accent { color: #F97316; }
    .fp-hero-sub {
        font-size: clamp(0.95rem, 1.2vw, 1.05rem);
        line-height: 1.56;
        color: #52525B;
        margin: 0 0 1.2rem 0;
        max-width: 520px;
    }

    /* Clean Cards (stable, no layout shift or sibling hiding) */
    .fp-card {
        background: #FFFFFF;
        border: 1px solid #ECE7DD;
        border-radius: 18px;
        padding: 1.15rem 1.25rem;
        box-shadow: 0 2px 10px rgba(24, 24, 27, 0.035);
        transition: border-color 0.14s ease, box-shadow 0.14s ease;
        height: 100%;
    }
    .fp-card:hover {
        border-color: #FED7AA;
        box-shadow: 0 6px 18px rgba(24, 24, 27, 0.06);
    }
    .fp-card-peach { background: linear-gradient(135deg, #FFF7ED 0%, #FFFFFF 75%); border-color: #FED7AA; }
    .fp-card-mint { background: linear-gradient(135deg, #ECFDF5 0%, #FFFFFF 78%); border-color: #A7F3D0; }
    .fp-card-butter { background: linear-gradient(135deg, #FEFCE8 0%, #FFFFFF 78%); border-color: #FDE68A; }

    .fp-step-num {
        display: inline-block;
        font-family: 'Bricolage Grotesque', sans-serif;
        font-weight: 800;
        font-size: 1.55rem;
        line-height: 1;
        color: #F97316;
        letter-spacing: -0.04em;
        margin-bottom: 0.55rem;
    }
    .fp-card-title {
        font-family: 'Bricolage Grotesque', sans-serif;
        font-size: 1.08rem;
        font-weight: 700;
        color: #18181B;
        margin-bottom: 0.25rem;
    }
    .fp-card-text { font-size: 0.89rem; color: #52525B; line-height: 1.5; }

    /* KPIs & Banners */
    .fp-kpi-label {
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #71717A;
        margin-bottom: 0.22rem;
    }
    .fp-kpi-value {
        font-family: 'Bricolage Grotesque', sans-serif;
        font-size: 1.6rem;
        font-weight: 800;
        color: #18181B;
        line-height: 1.18;
    }
    .fp-kpi-sub { font-size: 0.8rem; color: #71717A; margin-top: 0.2rem; }
    .fp-val-green { color: #059669; }
    .fp-val-red { color: #DC2626; }
    .fp-val-amber { color: #D97706; }

    .fp-win-banner {
        background: linear-gradient(125deg, #064E3B 0%, #059669 100%);
        color: #FFFFFF;
        border-radius: 18px;
        padding: 1.15rem 1.35rem;
        margin: 0.4rem 0 1rem 0;
        box-shadow: 0 8px 22px rgba(5, 150, 105, 0.20);
    }
    .fp-win-title {
        font-family: 'Bricolage Grotesque', sans-serif;
        font-size: 1.28rem;
        font-weight: 800;
        margin-bottom: 0.2rem;
        color: #FFFFFF;
    }
    .fp-win-meta { font-size: 0.84rem; color: #D1FAE5; }

    .fp-fee-card {
        background: #FFFFFF;
        border: 1px solid #ECE7DD;
        border-left: 5px solid #F97316;
        border-radius: 16px;
        padding: 0.95rem 1.1rem;
        margin-bottom: 0.7rem;
        box-shadow: 0 2px 8px rgba(24, 24, 27, 0.03);
    }
    .fp-fee-say {
        background: #F0FDF4;
        border: 1px solid #BBF7D0;
        border-radius: 10px;
        padding: 0.45rem 0.72rem;
        margin-top: 0.5rem;
        font-size: 0.85rem;
        color: #166534;
    }

    .fp-chip {
        display: inline-block;
        font-size: 0.7rem;
        font-weight: 700;
        padding: 0.18rem 0.55rem;
        border-radius: 999px;
        letter-spacing: 0.03em;
        text-transform: uppercase;
    }
    .fp-chip-red { background: #FEE2E2; color: #B91C1C; }
    .fp-chip-amber { background: #FEF3C7; color: #B45309; }
    .fp-chip-green { background: #DCFCE7; color: #15803D; }
    .fp-chip-dark { background: #18181B; color: #FFFFFF; }

    .fp-helpline {
        background: #F4EFE6;
        border: 1px solid #E6DEC8;
        color: #27272A;
        border-radius: 18px;
        padding: 1.05rem 1.35rem;
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        gap: 0.9rem;
        margin-top: 2rem;
    }
    .fp-helpline b { color: #C2410C; }
    .fp-help-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.3rem;
        background: #FFFFFF;
        border: 1px solid #E6DEC8;
        border-radius: 999px;
        padding: 0.32rem 0.78rem;
        font-size: 0.83rem;
        color: #18181B;
        font-weight: 600;
    }

    .fp-ladder-step {
        background: #FFFFFF;
        border: 1px solid #ECE7DD;
        border-radius: 14px;
        padding: 0.7rem 0.95rem;
        margin-bottom: 0.5rem;
        font-size: 0.9rem;
        color: #27272A;
    }
    .fp-source-card {
        background: #FFFFFF;
        border: 1px solid #ECE7DD;
        border-radius: 14px;
        padding: 0.88rem 1rem;
        margin-bottom: 0.65rem;
    }
    .fp-dost-header {
        background: linear-gradient(125deg, #FFF7ED 0%, #FEFCE8 55%, #ECFDF5 100%);
        border: 1px solid #F3E8D4;
        border-radius: 20px;
        padding: 1.15rem 1.35rem;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        gap: 1.05rem;
    }
    .fp-latency-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        background: #FFFFFF;
        border: 1px solid #EAE4D8;
        color: #3F3F46;
        border-radius: 999px;
        padding: 0.25rem 0.75rem;
        font-size: 0.76rem;
        font-weight: 700;
    }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: transparent;
        flex-wrap: wrap !important;
    }
    .stTabs [data-baseweb="tab"] {
        background: #FFFFFF;
        border: 1px solid #ECE7DD;
        border-radius: 12px;
        padding: 0.48rem 0.95rem;
        font-weight: 700;
        font-size: 0.9rem;
        white-space: nowrap;
        margin: 0 !important;
    }
    .stTabs [aria-selected="true"] {
        background: #18181B !important;
        color: #FFFFFF !important;
        border-color: #18181B !important;
    }

    /* Bottom chat input alignment */
    [data-testid="stBottomBlockContainer"] {
        max-width: 1180px !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
    }
    [data-testid="stBottom"] {
        background: linear-gradient(to top, #FAF8F5 80%, rgba(250, 248, 245, 0)) !important;
    }

    /* ==============================================================
       TABLET (641px – 1024px) — 2-ROW NAVBAR & 2x2 GRIDS
       ============================================================== */
    @media (max-width: 1024px) {
        .block-container {
            padding: 0.9rem 1.25rem 2.2rem 1.25rem !important;
        }
        [data-testid="stBottomBlockContainer"] {
            padding-left: 1.25rem !important;
            padding-right: 1.25rem !important;
        }

        /* Explicit 4-column, 2-row Grid — IMPOSSIBLE to overlap */
        .st-key-fp_navbar [data-testid="stHorizontalBlock"] {
            grid-template-columns: 1fr 1fr 1fr 1fr !important;
            grid-template-rows: auto auto !important;
            row-gap: 0.65rem !important;
            column-gap: 0.5rem !important;
            align-items: center !important;
        }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(1) { grid-column: 1 / 3 !important; grid-row: 1 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(6) { grid-column: 3 / 4 !important; grid-row: 1 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(7) { grid-column: 4 / 5 !important; grid-row: 1 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(2) { grid-column: 1 / 2 !important; grid-row: 2 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(3) { grid-column: 2 / 3 !important; grid-row: 2 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(4) { grid-column: 3 / 4 !important; grid-row: 2 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(5) { grid-column: 4 / 5 !important; grid-row: 2 !important; }

        /* Clean 2x2 grids for sample bills & KPI rows on tablet with crisp vertical spacing */
        .stMain [data-testid="stHorizontalBlock"]:not(.st-key-fp_navbar [data-testid="stHorizontalBlock"]) {
            flex-wrap: wrap !important;
            gap: 0.85rem !important;
        }
        .stMain [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            min-width: 46% !important;
            flex: 1 1 46% !important;
            margin-bottom: 0.45rem !important;
        }
        .fp-card {
            height: auto !important;
            margin-bottom: 0.4rem !important;
        }
    }

    /* ==============================================================
       MOBILE (<= 640px) — CLEAN 4-ROW GRID NAVBAR & 1-COL STACK
       ============================================================== */
    @media (max-width: 640px) {
        .block-container {
            padding: 0.7rem 0.85rem 2rem 0.85rem !important;
        }
        [data-testid="stBottomBlockContainer"] {
            padding-left: 0.85rem !important;
            padding-right: 0.85rem !important;
        }

        .st-key-fp_navbar {
            background: #FFFFFF !important;
            border: 1px solid #EAE4D8 !important;
            border-radius: 18px !important;
            padding: 0.7rem 0.75rem !important;
            margin-bottom: 1.25rem !important;
            box-shadow: 0 4px 14px rgba(24, 24, 27, 0.04) !important;
        }
        /* Explicit mathematically guaranteed non-overlapping mobile grid */
        .st-key-fp_navbar [data-testid="stHorizontalBlock"] {
            grid-template-columns: repeat(4, 1fr) !important;
            grid-template-rows: 46px 40px 40px 42px !important;
            row-gap: 0.65rem !important;
            column-gap: 0.45rem !important;
            align-items: center !important;
        }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(1) { grid-column: 1 / 5 !important; grid-row: 1 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(2) { grid-column: 1 / 3 !important; grid-row: 2 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(3) { grid-column: 3 / 5 !important; grid-row: 2 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(4) { grid-column: 1 / 3 !important; grid-row: 3 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(5) { grid-column: 3 / 5 !important; grid-row: 3 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(6) { grid-column: 1 / 4 !important; grid-row: 4 !important; }
        .st-key-fp_navbar [data-testid="stColumn"]:nth-child(7) { grid-column: 4 / 5 !important; grid-row: 4 !important; }

        .fp-brand {
            justify-content: center !important;
            font-size: 1.38rem !important;
            line-height: 1.3 !important;
            min-height: 44px !important;
            padding: 0 !important;
            margin: 0 !important;
        }
        .st-key-fp_navbar .stButton > button {
            font-size: 0.84rem !important;
            padding: 0.4rem 0.45rem !important;
            min-height: 38px !important;
            border: 1px solid #ECE7DD !important;
            background: #FAF8F5 !important;
        }
        .st-key-fp_navbar .stButton > button[kind="primary"] {
            background: #FFF1E6 !important;
            color: #C2410C !important;
            border-color: #FED7AA !important;
        }

        /* Stack all page columns cleanly 1 per row with comfortable gap */
        .stMain [data-testid="stHorizontalBlock"] {
            gap: 0.75rem !important;
        }
        .stMain [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            min-width: 100% !important;
            flex: 1 1 100% !important;
            margin-bottom: 0 !important;
        }
        .fp-card {
            height: auto !important;
            margin-bottom: 0.75rem !important;
        }

        /* Short tabs fit comfortably on ONE row with zero cutoff */
        .stTabs [data-baseweb="tab-list"] {
            gap: 6px !important;
            flex-wrap: nowrap !important;
        }
        .stTabs [data-baseweb="tab"] {
            font-size: 0.8rem !important;
            padding: 0.42rem 0.65rem !important;
            flex: 1 1 auto !important;
            justify-content: center !important;
        }

        .fp-hero-title { font-size: 1.95rem !important; }
        .fp-dost-header {
            flex-direction: column;
            text-align: center;
            padding: 1rem 0.9rem;
            gap: 0.6rem;
        }
        .fp-helpline {
            flex-direction: column;
            align-items: flex-start;
            padding: 0.95rem 1rem;
        }
        .fp-kpi-value { font-size: 1.42rem; }
    }
</style>
"""


def inject_theme() -> None:
    st.markdown(_THEME_CSS, unsafe_allow_html=True)


def render_top_navbar(engine: FairPlayEngine, current_key: str) -> None:
    """Clean CSS-Grid top navbar — zero overlap on desktop, tablet, or mobile."""
    pages = st.session_state["_pages"]

    with st.container(key="fp_navbar"):
        col_brand, col_home, col_check, col_dost, col_hist, col_lang, col_set = st.columns(
            [1.4, 0.85, 1.0, 1.0, 1.0, 1.3, 0.6],
            vertical_alignment="center",
        )

        with col_brand:
            st.markdown(
                '<div class="fp-brand"><span>⚖️</span><span>FairPlay<span class="fp-brand-dot">.</span></span></div>',
                unsafe_allow_html=True,
            )

        with col_home:
            if st.button(
                "Home",
                key="nav_home",
                type="primary" if current_key == "home" else "secondary",
                width="stretch",
            ):
                if current_key != "home":
                    st.switch_page(pages["home"])

        with col_check:
            if st.button(
                "Check Bill",
                key="nav_check",
                type="primary" if current_key == "check" else "secondary",
                width="stretch",
            ):
                if current_key != "check":
                    st.switch_page(pages["check"])

        with col_dost:
            if st.button(
                "Ask Dost",
                key="nav_dost",
                type="primary" if current_key == "dost" else "secondary",
                width="stretch",
            ):
                if current_key != "dost":
                    st.switch_page(pages["dost"])

        with col_hist:
            if st.button(
                "Saved Bills",
                key="nav_hist",
                type="primary" if current_key == "history" else "secondary",
                width="stretch",
            ):
                if current_key != "history":
                    st.switch_page(pages["history"])

        with col_lang:
            lang = st.selectbox(
                "Language",
                options=list(LANGUAGES.keys()),
                format_func=lambda k: LANGUAGES[k],
                index=list(LANGUAGES.keys()).index(st.session_state.get("language", "en")),
                label_visibility="collapsed",
                key="top_lang_select",
            )
            st.session_state.language = lang

        with col_set:
            with st.popover("⚙️"):
                st.markdown(
                    '<div style="font-family:\'Bricolage Grotesque\',sans-serif; font-size:1.05rem; font-weight:800; color:#18181B; margin-bottom:0.45rem;">Quick Settings</div>',
                    unsafe_allow_html=True,
                )
                st.session_state.use_web_research = st.toggle(
                    "Live prices & law search",
                    value=st.session_state.get("use_web_research", engine.has_tavily),
                    disabled=not engine.has_tavily,
                    key="pop_web_toggle",
                )
                st.session_state.use_cache = st.toggle(
                    "Instant saved replay",
                    value=st.session_state.get("use_cache", True),
                    key="pop_cache_toggle",
                )
                st.divider()
                status_html = (
                    f'<span style="color:#059669; font-weight:700;">● AI Ready</span> ({esc(engine.default_model)})'
                    if engine.has_gemini
                    else '<span style="color:#D97706; font-weight:700;">● Add GEMINI_API_KEY in .env</span>'
                )
                st.markdown(
                    f'<div style="font-size:0.84rem; color:#27272A; line-height:1.65;">'
                    f'{status_html}<br/>'
                    f'📞 Helpline: <b>1915</b> (Free)<br/>'
                    f'💬 WhatsApp: <b>8800001915</b>'
                    f'</div>',
                    unsafe_allow_html=True,
                )


def render_footer() -> None:
    st.markdown(
        """
        <div class="fp-helpline">
            <div>
                <div style="font-family:'Bricolage Grotesque',sans-serif; font-size:1.05rem; font-weight:800; color:#18181B;">
                    Free Indian Consumer Helplines
                </div>
                <div style="font-size:0.82rem; color:#52525B;">
                    Protected under the Consumer Protection Act, 2019 — friendly guidance, not formal legal advice.
                </div>
            </div>
            <div style="display:flex; flex-wrap:wrap; gap:0.55rem;">
                <span class="fp-help-pill">📞 Call <b>1915</b></span>
                <span class="fp-help-pill">💬 WhatsApp <b>8800001915</b></span>
                <span class="fp-help-pill">🌐 <b>edaakhil.nic.in</b></span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def active_bill_pill(result: Optional[AuditResult]) -> str:
    if result is None:
        return "No bill loaded yet — ask any Indian consumer question!"
    a = result.audit
    return f"Bill loaded: {a.provider_name} • {format_currency(a.total_bill_amount, a.currency)}"
