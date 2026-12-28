"""FairPlay AI — India-First Fast Bill Auditor, Rights Guide & Dost AI Engine.

Optimized for:
    - Indian Rupees (₹ / INR) by default, smartly detecting USD/EUR/GBP when present.
    - Simple everyday explanations in Simple English, Easy Hinglish, or Hindi.
    - Grounding in real Indian consumer laws (Consumer Protection Act 2019, TRAI,
      CGRF/SERC, RBI Ombudsman, NCH 1915, E-Daakhil).
    - Fast ~4–5s single-call grounded Gemini pipeline + parallel Tavily search + ~1s Dost chat
      + ~2ms SQLite SHA-256 caching.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import fitz  # PyMuPDF — renders scanned PDFs cleanly for Vision OCR
import yaml
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from pypdf import PdfReader
from tavily import TavilyClient

# Prevent benign WinError 10054 noise in Windows asyncio loops used by Streamlit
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

BASE_DIR = Path(__file__).resolve().parent
CONFIG_DIR = BASE_DIR / "config"
DB_PATH = BASE_DIR / "fairplay_vault.db"

load_dotenv(BASE_DIR / ".env")

DEFAULT_MODEL = "gemini-2.5-flash"
FAST_LITE_MODEL = "gemini-3.1-flash-lite"
DEEP_MODEL = "gemini-2.5-flash"
FALLBACK_MODELS = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"]
MAX_BILL_CHARS = 10_000
MAX_IMAGE_SIDE = 1600
MAX_VISION_PDF_PAGES = 3
TAVILY_TIMEOUT_SEC = 4.5
GEMINI_TIMEOUT_MS = 10_000

LANGUAGES: Dict[str, str] = {
    "en": "Simple English",
    "hinglish": "Easy Hinglish",
    "hi": "हिंदी (Hindi)",
}

LANGUAGE_INSTRUCTIONS: Dict[str, str] = {
    "en": "Write ALL explanations, summaries, scripts, and advice in very simple, everyday Indian English (easy enough for a student or grandparent to understand). Avoid heavy legal words.",
    "hinglish": "Write ALL explanations, summaries, scripts, and advice in warm, natural, easy Hinglish (Hindi written in English/Roman letters mixed with simple English words, like 'Aapke bill mein ₹350 extra charge laga hai...'). Keep JSON keys in English.",
    "hi": "Write ALL explanations, summaries, scripts, and advice in clear, simple, everyday Devanagari Hindi (सरल हिंदी). Keep JSON keys and URLs in English.",
}

CURRENCY_SYMBOLS: Dict[str, str] = {
    "INR": "₹",
    "USD": "$",
    "GBP": "£",
    "EUR": "€",
    "CAD": "CA$",
    "AUD": "A$",
}

# Realistic Indian everyday bills so anyone can test in 1 click
SAMPLE_BILLS: Dict[str, Dict[str, str]] = {
    "airtel_wifi": {
        "emoji": "📶",
        "title": "Airtel WiFi Bill",
        "city": "Bengaluru",
        "amount": "₹1,849",
        "tag": "Broadband",
        "provider": "Airtel Xstream Fiber",
        "text": """AIRTEL XSTREAM FIBER
Monthly Broadband Bill | Customer ID: 080-4418-2910
Service Address: Indiranagar, Bengaluru, Karnataka 560038
Billing Cycle: 15 Nov 2026 - 14 Dec 2026 | Due Date: 28 Dec 2026

Plan & Charges:
- Airtel Fiber 200 Mbps (Promo Expired, jumped from ₹999) .... ₹1,299.00
- WiFi Router Monthly Rental Charge (already paid deposit) .... ₹150.00
- Unrequested OTT Entertainment Pack (Auto-Activated) ......... ₹199.00
- Paper Bill & Convenience Fee ................................ ₹50.00
- Late Fee (grace period waived earlier on call) .............. ₹100.00
- Taxes / Adjustments ......................................... ₹51.00
-----------------------------------------------------------------------
TOTAL PAYABLE AMOUNT: ₹1,849.00
Note: No consent SMS logged for OTT pack activation.
""",
    },
    "electricity_bill": {
        "emoji": "⚡",
        "title": "Electricity Bill",
        "city": "Pune",
        "amount": "₹4,820",
        "tag": "Power",
        "provider": "MSEDCL / Electricity Board",
        "text": """MAHARASHTRA STATE ELECTRICITY BILL (MSEDCL)
Consumer No: 170029481022 | Tariff Category: LT-II Commercial (Error - Home Use!)
Service Address: Kothrud, Pune, Maharashtra 411038
Billing Month: Nov 2026 | Meter Reading: Estimated (No physical reading)

Charges:
- Energy Charges (310 Units at Commercial Rate instead of Home)  ₹3,920.00
- Meter Rental Double Charge (Own meter installed) ............ ₹180.00
- Unexplained Security Deposit Adjustment ..................... ₹450.00
- Late Payment Penalty (Previous bill paid on UPI on time) .... ₹270.00
-----------------------------------------------------------------------
TOTAL BILL AMOUNT: ₹4,820.00
Note: Actual residence is domestic flat (LT-I tariff applies).
""",
    },
    "mobile_postpaid": {
        "emoji": "📱",
        "title": "Mobile Postpaid",
        "city": "Mumbai",
        "amount": "₹1,197",
        "tag": "Mobile",
        "provider": "Vi Postpaid",
        "text": """VODAFONE IDEA (Vi) POSTPAID STATEMENT
Mobile No: 98200-XXXXX | Billing Address: Andheri West, Mumbai, Maharashtra 400053
Bill Period: 01 Nov 2026 - 30 Nov 2026

Charges:
- Vi Max 501 Postpaid Plan .................................... ₹501.00
- Caller Tune + Games VAS Pack (Never Requested) .............. ₹198.00
- International Roaming Pack (Auto-Renewed after trip ended) .. ₹299.00
- Convenience / SMS Alert Fee ................................. ₹49.00
- Late Fee & GST adjustment ................................... ₹150.00
-----------------------------------------------------------------------
TOTAL DUE: ₹1,197.00
Note: Paperless billing active. Customer returned from Dubai on 15 Oct 2026.
""",
    },
    "hospital_bill": {
        "emoji": "🏥",
        "title": "Clinic / Hospital Bill",
        "city": "Delhi",
        "amount": "₹6,450",
        "tag": "Healthcare",
        "provider": "CityCare Diagnostic & Clinic",
        "text": """CITYCARE DIAGNOSTIC & MULTI-SPECIALITY CLINIC
Patient Invoice | Location: Saket, New Delhi 110017
Date: 18 Dec 2026

Itemized Charges:
- Doctor Consultation Fee ..................................... ₹1,000.00
- Complete Blood Count (CBC) Test ............................. ₹650.00
- Complete Blood Count (CBC) Test (Charged Twice!) ............ ₹650.00
- Disposable Gloves, Mask & Syringe Kit (MRP ₹180) ............ ₹1,450.00
- Mandatory Sanitization & Admin Handling Charge .............. ₹900.00
- Unrequested "Full Body Vitamin Screening" Add-On ............ ₹1,800.00
-----------------------------------------------------------------------
TOTAL PAYABLE: ₹6,450.00
Note: Patient only requested consultation + 1 CBC blood test.
""",
    },
}


# =====================================================================
# 1. PYDANTIC SCHEMAS (SIMPLE, FLAT & INDIA-FIRST)
# =====================================================================
class BillItemAnomaly(BaseModel):
    item_name: str = Field(..., description="Short name of the extra or unfair charge.")
    cost: float = Field(..., description="Numeric amount in the bill's currency (usually INR).")
    severity: str = Field(..., description="One of: High, Medium, Low.")
    category: str = Field(
        ...,
        description="Short tag e.g. Double Charge, Above MRP, Expired Offer, Fake Add-On, Wrong Tariff, Late Fee, Hidden Rental.",
    )
    reason_for_targeting: str = Field(
        ..., description="One super simple sentence explaining why this charge looks unfair or extra."
    )
    what_to_say: str = Field(
        ..., description="One exact short line the user can say to challenge this charge."
    )


class StructuredBillAudit(BaseModel):
    provider_name: str = Field(..., description="Company, board, hospital, or shop name.")
    service_type: str = Field(..., description="E.g., WiFi Broadband, Electricity Bill, Mobile Postpaid, Hospital Bill, Gym.")
    user_location: str = Field(..., description="Indian city/state or location from bill, or India.")
    currency: str = Field(..., description="3-letter ISO currency code. Default to INR for Indian bills or unclear currency.")
    billing_period: str = Field(..., description="Bill month/date, or Unknown.")
    total_bill_amount: float = Field(..., description="Total bill amount payable.")
    estimated_savings_low: float = Field(..., description="Safe realistic money the user can get back/save.")
    estimated_savings_high: float = Field(..., description="Best-case money the user can get back/save (<= total_bill_amount).")
    bill_risk_score: int = Field(..., description="1 (fair bill) to 100 (heavily overcharged).")
    executive_summary: str = Field(..., description="2 short, super-friendly sentences explaining what happened and how much they can save.")
    targeted_anomalies: List[BillItemAnomaly] = Field(..., description="Up to 5 highest-impact extra/unfair charges.")


class ResearchFinding(BaseModel):
    title: str
    url: str
    snippet: str
    source_type: str = Field(default="market", description="'market' or 'legal'")


class ResearchBundle(BaseModel):
    market_findings: List[ResearchFinding] = Field(default_factory=list)
    legal_findings: List[ResearchFinding] = Field(default_factory=list)
    search_status: str = Field(default="ok", description="'ok', 'skipped', 'partial', or 'unavailable'")
    note: str = ""


class ObjectionHandler(BaseModel):
    agent_pushback: str = Field(..., description="What the company staff might say to refuse.")
    your_response: str = Field(..., description="Polite, confident exact reply the user can say back.")


class NegotiationPlaybook(BaseModel):
    headline: str = Field(..., description="Short friendly win headline e.g. 'You can likely save ₹400–₹750 on this bill'.")
    quick_action_steps: List[str] = Field(..., description="3-4 very simple ordered steps anyone can follow.")
    key_leverage_points: List[str] = Field(..., description="3 concise points about Indian law or cheaper fair rates.")
    indian_law_basis: str = Field(
        ...,
        description="Plain-language summary of which Indian law/rule protects the user (e.g., Consumer Protection Act 2019, TRAI, SERC/CGRF, RBI Ombudsman, NCH 1915, E-Daakhil).",
    )
    escalation_steps: List[str] = Field(
        ...,
        description="4-step Indian complaint ladder: 1) Customer care/WhatsApp, 2) Nodal/Grievance Officer email, 3) National Consumer Helpline 1915 / WhatsApp 8800001915, 4) E-Daakhil online complaint.",
    )
    whatsapp_script: str = Field(..., description="Short, polite, firm WhatsApp / SMS message (<=70 words) with exact ₹ figures.")
    dispute_email_subject: str = Field(..., description="Short clear email subject line.")
    dispute_email_body: str = Field(..., description="Simple 3-paragraph email (<=95 words) separated by \\n\\n with real figures.")
    phone_script: str = Field(..., description="Simple call script (<=90 words) separated by \\n\\n lines: Opening:, Proof:, Ask:, Close:.")
    objection_handlers: List[ObjectionHandler] = Field(..., description="2-3 common excuses and exact polite replies.")
    disclaimer: str = Field(..., description="One short friendly line: informational help, not formal legal advice.")


class FullBillAnalysis(BaseModel):
    """Combined single-call schema for fast ~4-5s grounded output."""
    audit: StructuredBillAudit
    playbook: NegotiationPlaybook


class StageTimings(BaseModel):
    extract_ms: int = 0
    audit_ms: int = 0
    research_ms: int = 0
    negotiate_ms: int = 0
    total_ms: int = 0


class AuditResult(BaseModel):
    audit_id: Optional[int] = None
    file_hash: str
    source_label: str
    raw_text: str
    extraction_method: str
    audit: StructuredBillAudit
    research: ResearchBundle
    playbook: NegotiationPlaybook
    timings: StageTimings
    model_used: str
    mode: str = "fast"
    language: str = "en"
    cache_hit: bool = False
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# =====================================================================
# 2. FORMATTING & INDIA-FIRST HELPER UTILITIES
# =====================================================================
def _format_indian_number(num: float) -> str:
    """Format number with Indian grouping (e.g., 125000 -> 1,25,000)."""
    rounded = round(float(num), 2)
    is_whole = rounded == int(rounded)
    int_part = str(abs(int(rounded)))
    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        int_str = ",".join(groups) + "," + last3
    else:
        int_str = int_part
    sign = "-" if rounded < 0 else ""
    if is_whole:
        return f"{sign}{int_str}"
    dec_part = f"{abs(rounded):.2f}".split(".")[1]
    return f"{sign}{int_str}.{dec_part}"


def format_currency(amount: float, currency: str = "INR") -> str:
    cur = (currency or "INR").upper()
    symbol = CURRENCY_SYMBOLS.get(cur, f"{cur} ")
    if cur == "INR":
        return f"{symbol}{_format_indian_number(amount)}"
    rounded = round(float(amount), 2)
    if rounded == int(rounded):
        return f"{symbol}{int(rounded):,}"
    return f"{symbol}{rounded:,.2f}"


def compute_content_hash(data: bytes | str) -> str:
    payload = data.encode("utf-8", errors="ignore") if isinstance(data, str) else data
    return hashlib.sha256(payload).hexdigest()[:24]


def resolve_model_name(requested: Optional[str] = None, mode: str = "fast") -> str:
    """Resolve optimal live Gemini model, auto-redirecting deprecated 404 names."""
    fallback_default = DEEP_MODEL if mode == "deep" else DEFAULT_MODEL
    raw = (requested or os.getenv("GEMINI_MODEL") or fallback_default).strip()
    if raw.lower().startswith("gemini/"):
        raw = raw.split("/", 1)[1]
    if raw.lower().startswith("models/"):
        raw = raw.split("/", 1)[1]
    if raw.lower().startswith(("gpt-", "o1-", "o3-")) or raw in ("gemini-2.0-flash", "gemini-2.5-flash-lite"):
        return fallback_default
    return raw or fallback_default


_KNOWN_PROVIDERS = [
    ("Airtel", "Broadband / Mobile"),
    ("JioFiber", "Broadband Internet"),
    ("Jio", "Mobile / Broadband"),
    ("Vodafone", "Mobile Postpaid"),
    ("Vi ", "Mobile Postpaid"),
    ("BSNL", "Broadband / Mobile"),
    ("ACT Fibernet", "Broadband Internet"),
    ("Tata Play", "DTH / Broadband"),
    ("Hathway", "Broadband Internet"),
    ("MSEDCL", "Electricity Bill"),
    ("Mahavitaran", "Electricity Bill"),
    ("BESCOM", "Electricity Bill"),
    ("Tata Power", "Electricity Bill"),
    ("Adani Electricity", "Electricity Bill"),
    ("BSES", "Electricity Bill"),
    ("TPDDL", "Electricity Bill"),
    ("CESC", "Electricity Bill"),
    ("Hospital", "Hospital Bill"),
    ("Clinic", "Hospital Bill"),
    ("Diagnostic", "Hospital Bill"),
    ("Apollo", "Hospital Bill"),
    ("Fortis", "Hospital Bill"),
    ("Max Health", "Hospital Bill"),
    ("Cult", "Gym Membership"),
    ("Gold's Gym", "Gym Membership"),
    ("Fitness", "Gym Membership"),
    ("HDFC", "Bank / Credit Card"),
    ("ICICI", "Bank / Credit Card"),
    ("SBI", "Bank / Credit Card"),
    ("Axis Bank", "Bank / Credit Card"),
    ("IndiGo", "Flight / Travel"),
    ("Swiggy", "Food Delivery"),
    ("Zomato", "Food Delivery"),
    ("Spectrum", "Broadband Internet"),
    ("AT&T", "Wireless Mobile"),
    ("Verizon", "Wireless Mobile"),
]

_INDIAN_CITIES = [
    "Bengaluru", "Bangalore", "Mumbai", "New Delhi", "Delhi", "Pune",
    "Hyderabad", "Chennai", "Kolkata", "Ahmedabad", "Jaipur", "Lucknow",
    "Noida", "Gurugram", "Gurgaon", "Chandigarh", "Kochi", "Indore",
    "Bhopal", "Surat", "Nagpur", "Patna", "Bhubaneswar",
]

_US_CITY_STATE_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}),\s*([A-Z]{2})(?:\s+\d{5})?\b")


def _detect_currency_hint(bill_text: str) -> str:
    if "₹" in bill_text or re.search(r"\b(rs\.?|inr|rupees?)\b", bill_text, re.I):
        return "INR"
    if any(city.lower() in bill_text.lower() for city in _INDIAN_CITIES):
        return "INR"
    if "$" in bill_text or re.search(r"\busd\b", bill_text, re.I):
        return "USD"
    return "INR"


def _quick_extract_hints(bill_text: str) -> Optional[Tuple[str, str, str, str]]:
    """Instant <1ms heuristic extraction returning (provider, service, location, currency)."""
    head = bill_text[:2500]
    lower = head.lower()
    currency = _detect_currency_hint(head)

    provider = ""
    service = ""
    for kw, svc in _KNOWN_PROVIDERS:
        if kw.lower() in lower:
            provider = kw.strip()
            service = svc
            break

    if any(w in lower for w in ("fiber", "broadband", "wifi", "mbps")):
        service = "Broadband Internet"
    elif any(w in lower for w in ("electricity", "kwh", "meter", "units", "tariff", "msedcl", "bescom")):
        service = "Electricity Bill"
    elif any(w in lower for w in ("hospital", "clinic", "diagnostic", "patient", "cbc", "syringe")):
        service = "Hospital Bill"
    elif any(w in lower for w in ("postpaid", "mobile", "roaming", "caller tune", "vas")):
        service = "Mobile Postpaid"

    location = ""
    for city in _INDIAN_CITIES:
        if city.lower() in lower:
            location = f"{city}, India"
            break
    if not location:
        m = _US_CITY_STATE_RE.search(head)
        if m:
            location = f"{m.group(1)}, {m.group(2)}"
        elif currency == "INR":
            location = "India"

    if provider and service:
        return provider, service, location, currency
    return None


def render_playbook_markdown(result: AuditResult) -> str:
    """Generate a clean, simple Markdown report ready to share or print."""
    a = result.audit
    p = result.playbook
    t = result.timings
    cur = a.currency

    lines = [
        f"# FairPlay AI Report — {a.provider_name} ({a.service_type})",
        "",
        f"> **{p.headline}**",
        "",
        f"- **Place:** {a.user_location}  |  **Bill Date:** {a.billing_period}",
        f"- **Total Bill:** {format_currency(a.total_bill_amount, cur)}  |  "
        f"**Money You Can Save:** {format_currency(a.estimated_savings_low, cur)} – {format_currency(a.estimated_savings_high, cur)}",
        f"- **Overcharge Risk:** {a.bill_risk_score}/100  |  **Checked In:** {t.total_ms / 1000:.2f}s",
        "",
        "## Simple Summary",
        a.executive_summary,
        "",
        "## What To Do Step-by-Step",
    ]
    for idx, step in enumerate(p.quick_action_steps, 1):
        lines.append(f"{idx}. {step}")

    lines.extend(["", "## Extra Charges Found", "", "| Charge | Amount | Level | Why It's Unfair | What To Say |", "|---|---:|---|---|---|"])
    for item in a.targeted_anomalies:
        lines.append(
            f"| {item.item_name} | {format_currency(item.cost, cur)} | {item.severity} | {item.reason_for_targeting} | {item.what_to_say} |"
        )

    lines.extend(["", "## Your Rights (Indian Consumer Law)", p.indian_law_basis])
    if p.escalation_steps:
        lines.extend(["", "## Complaint Ladder (If They Don't Listen)"])
        for idx, s in enumerate(p.escalation_steps, 1):
            lines.append(f"{idx}. {s}")

    lines.extend(["", "## WhatsApp / SMS Message", "```text", p.whatsapp_script, "```"])
    lines.extend(["", "## Complaint Email", f"**Subject:** `{p.dispute_email_subject}`", "", "```text", p.dispute_email_body, "```"])
    lines.extend(["", "## Phone Call Script", "```text", p.phone_script, "```"])

    if p.objection_handlers:
        lines.extend(["", "## If They Say No — Reply Like This"])
        for obj in p.objection_handlers:
            lines.append(f"- **If they say:** *\"{obj.agent_pushback}\"*  \n  **You say:** {obj.your_response}")

    if result.research.market_findings or result.research.legal_findings:
        lines.extend(["", "## Helpful Links & Sources"])
        for f in result.research.market_findings + result.research.legal_findings:
            lines.append(f"- [{f.title}]({f.url}) — {f.snippet}")

    lines.extend(["", "---", f"*{p.disclaimer}*"])
    return "\n".join(lines)


# =====================================================================
# 3. DATABASE & CACHING LAYER (SAFE SCHEMA MIGRATION + FULL CLEANUP)
# =====================================================================
_MIGRATION_COLUMNS = [
    ("file_hash", "TEXT"),
    ("user_location", "TEXT"),
    ("currency", "TEXT DEFAULT 'INR'"),
    ("estimated_savings_low", "REAL DEFAULT 0.0"),
    ("estimated_savings_high", "REAL DEFAULT 0.0"),
    ("risk_score", "INTEGER DEFAULT 0"),
    ("latency_ms", "INTEGER DEFAULT 0"),
    ("audit_json", "TEXT"),
    ("research_json", "TEXT"),
    ("negotiation_json", "TEXT"),
    ("timings_json", "TEXT"),
    ("model_used", "TEXT"),
    ("mode", "TEXT DEFAULT 'fast'"),
    ("language", "TEXT DEFAULT 'en'"),
    ("source_label", "TEXT"),
    ("extraction_method", "TEXT"),
]


@contextmanager
def _connect_db(db_path: Path = DB_PATH):
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_database(db_path: Path = DB_PATH) -> None:
    """Create or safely migrate the local SQLite audit vault."""
    with _connect_db(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                provider_name TEXT,
                service_type TEXT,
                total_charge REAL,
                raw_input TEXT,
                generated_package TEXT
            )
            """
        )
        existing_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(audit_logs)").fetchall()
        }
        for col_name, col_type in _MIGRATION_COLUMNS:
            if col_name not in existing_cols:
                conn.execute(f"ALTER TABLE audit_logs ADD COLUMN {col_name} {col_type}")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_audit_logs_hash ON audit_logs(file_hash)"
        )
        conn.commit()


def log_audit_result(result: AuditResult, db_path: Path = DB_PATH) -> int:
    init_database(db_path)
    markdown_package = render_playbook_markdown(result)
    with _connect_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO audit_logs (
                timestamp, provider_name, service_type, total_charge, raw_input, generated_package,
                file_hash, user_location, currency, estimated_savings_low, estimated_savings_high,
                risk_score, latency_ms, audit_json, research_json, negotiation_json, timings_json,
                model_used, mode, language, source_label, extraction_method
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result.created_at,
                result.audit.provider_name,
                result.audit.service_type,
                float(result.audit.total_bill_amount),
                result.raw_text,
                markdown_package,
                result.file_hash,
                result.audit.user_location,
                result.audit.currency,
                float(result.audit.estimated_savings_low),
                float(result.audit.estimated_savings_high),
                int(result.audit.bill_risk_score),
                int(result.timings.total_ms),
                result.audit.model_dump_json(),
                result.research.model_dump_json(),
                result.playbook.model_dump_json(),
                result.timings.model_dump_json(),
                result.model_used,
                result.mode,
                result.language,
                result.source_label,
                result.extraction_method,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def _row_to_audit_result(row: sqlite3.Row, cache_hit: bool = False) -> Optional[AuditResult]:
    try:
        if not row["audit_json"] or not row["negotiation_json"]:
            return None
        audit_data = json.loads(row["audit_json"])
        # Backwards compatibility for legacy saved rows missing newer fields
        for item in audit_data.get("targeted_anomalies", []):
            item.setdefault("what_to_say", "Please review and waive this extra charge.")
        audit = StructuredBillAudit.model_validate(audit_data)

        pb_data = json.loads(row["negotiation_json"])
        pb_data.setdefault("indian_law_basis", "Under the Consumer Protection Act, 2019, unfair charges and billing without consent can be disputed.")
        pb_data.setdefault("escalation_steps", [
            "Message or call customer support with your bill photo.",
            "Email the company's Nodal / Grievance Officer for written proof.",
            "Call National Consumer Helpline 1915 or WhatsApp 8800001915.",
            "File a free/low-cost online complaint on E-Daakhil (edaakhil.nic.in).",
        ])
        pb_data.setdefault("whatsapp_script", pb_data.get("chat_script", ""))
        playbook = NegotiationPlaybook.model_validate(pb_data)

        research = (
            ResearchBundle.model_validate_json(row["research_json"])
            if row["research_json"]
            else ResearchBundle()
        )
        timings = (
            StageTimings.model_validate_json(row["timings_json"])
            if row["timings_json"]
            else StageTimings(total_ms=int(row["latency_ms"] or 0))
        )
        return AuditResult(
            audit_id=int(row["id"]),
            file_hash=row["file_hash"] or "",
            source_label=row["source_label"] or row["provider_name"] or "Saved Bill",
            raw_text=row["raw_input"] or "",
            extraction_method=row["extraction_method"] or "Cached",
            audit=audit,
            research=research,
            playbook=playbook,
            timings=timings,
            model_used=row["model_used"] or DEFAULT_MODEL,
            mode=row["mode"] or "fast",
            language=row["language"] if "language" in row.keys() and row["language"] else "en",
            cache_hit=cache_hit,
            created_at=row["timestamp"] or "",
        )
    except Exception:
        return None


def get_cached_audit(file_hash: str, mode: str, db_path: Path = DB_PATH) -> Optional[AuditResult]:
    init_database(db_path)
    with _connect_db(db_path) as conn:
        row = conn.execute(
            """
            SELECT * FROM audit_logs
            WHERE file_hash = ? AND mode = ? AND audit_json IS NOT NULL
            ORDER BY id DESC LIMIT 1
            """,
            (file_hash, mode),
        ).fetchone()
    return _row_to_audit_result(row, cache_hit=True) if row else None


def get_audit_history(limit: int = 50, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    init_database(db_path)
    with _connect_db(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, timestamp, provider_name, service_type, user_location, currency,
                   total_charge, estimated_savings_low, estimated_savings_high,
                   risk_score, latency_ms, mode, model_used, source_label, language
            FROM audit_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_audit_by_id(audit_id: int, db_path: Path = DB_PATH) -> Optional[AuditResult]:
    init_database(db_path)
    with _connect_db(db_path) as conn:
        row = conn.execute("SELECT * FROM audit_logs WHERE id = ?", (audit_id,)).fetchone()
    return _row_to_audit_result(row, cache_hit=False) if row else None


def delete_audit_by_id(audit_id: int, db_path: Path = DB_PATH) -> None:
    init_database(db_path)
    with _connect_db(db_path) as conn:
        conn.execute("DELETE FROM audit_logs WHERE id = ?", (audit_id,))
        conn.commit()


def clear_all_audits(db_path: Path = DB_PATH) -> None:
    init_database(db_path)
    with _connect_db(db_path) as conn:
        conn.execute("DELETE FROM audit_logs")
        conn.commit()


def get_vault_stats(db_path: Path = DB_PATH) -> Dict[str, Any]:
    init_database(db_path)
    with _connect_db(db_path) as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS count,
                   COALESCE(SUM(CASE WHEN COALESCE(currency, 'INR') = 'INR' THEN estimated_savings_high ELSE 0 END), 0.0) AS inr_savings_high,
                   COALESCE(SUM(estimated_savings_high), 0.0) AS total_savings_high,
                   COALESCE(AVG(NULLIF(latency_ms, 0)), 0.0) AS avg_latency_ms
            FROM audit_logs
            """
        ).fetchone()
    return {
        "count": int(row["count"] or 0),
        "inr_savings_high": float(row["inr_savings_high"] or 0.0),
        "total_savings_high": float(row["total_savings_high"] or 0.0),
        "avg_latency_sec": round(float(row["avg_latency_ms"] or 0.0) / 1000.0, 2),
    }


# =====================================================================
# 4. FAST INDIA-FIRST MULTI-AGENT ENGINE
# =====================================================================
class FairPlayEngine:
    """Fast grounded bill checker, Indian rights guide, and Dost AI chat companion."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.gemini_api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
        self.tavily_api_key = (os.getenv("TAVILY_API_KEY") or "").strip()
        self.default_model = resolve_model_name(mode="fast")

        self.agents_config = self._load_yaml(CONFIG_DIR / "agents.yaml")
        self.tasks_config = self._load_yaml(CONFIG_DIR / "tasks.yaml")

        self._genai_client: Optional[genai.Client] = None
        if self.gemini_api_key and not self.gemini_api_key.startswith("your_"):
            self._genai_client = genai.Client(
                api_key=self.gemini_api_key,
                http_options={"timeout": GEMINI_TIMEOUT_MS},
            )

        self._tavily_client: Optional[TavilyClient] = None
        if self.tavily_api_key and not self.tavily_api_key.startswith("your_"):
            self._tavily_client = TavilyClient(api_key=self.tavily_api_key)

        init_database(self.db_path)

    @property
    def has_gemini(self) -> bool:
        return self._genai_client is not None

    @property
    def has_tavily(self) -> bool:
        return self._tavily_client is not None

    def _load_yaml(self, path: Path) -> Dict[str, Any]:
        with open(path, "r", encoding="utf-8") as fh:
            return yaml.safe_load(fh) or {}

    def _model_candidates(self, primary: Optional[str] = None, mode: str = "fast") -> List[str]:
        first = resolve_model_name(primary, mode=mode)
        candidates = [first]
        for m in FALLBACK_MODELS:
            if m not in candidates:
                candidates.append(m)
        return candidates

    def _generate_with_fallback(
        self,
        contents: Any,
        *,
        system_instruction: str = "",
        schema: Optional[type[BaseModel]] = None,
        temperature: float = 0.2,
        max_output_tokens: int = 2048,
        mode: str = "fast",
        model: Optional[str] = None,
    ) -> Tuple[Any, str]:
        if not self._genai_client:
            raise RuntimeError(
                "GEMINI_API_KEY is missing. Please add it in your .env file to start checking bills."
            )

        use_thinking = mode == "deep"
        last_err: Optional[Exception] = None

        for candidate in self._model_candidates(model, mode=mode):
            try:
                config_kwargs: Dict[str, Any] = {
                    "temperature": temperature,
                    "max_output_tokens": max_output_tokens,
                }
                if system_instruction:
                    config_kwargs["system_instruction"] = system_instruction
                if schema is not None:
                    config_kwargs["response_mime_type"] = "application/json"
                    config_kwargs["response_schema"] = schema
                if "2.5" in candidate and not use_thinking:
                    config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)

                resp = self._genai_client.models.generate_content(
                    model=candidate,
                    contents=contents,
                    config=types.GenerateContentConfig(**config_kwargs),
                )
                return resp, candidate
            except Exception as exc:
                last_err = exc
                err_str = str(exc).lower()
                if "api_key_invalid" in err_str or "invalid api key" in err_str:
                    raise RuntimeError("Invalid GEMINI_API_KEY. Please check your .env file.") from exc
                if "thinking" in err_str and "thinking_config" in config_kwargs:
                    try:
                        config_kwargs.pop("thinking_config", None)
                        resp = self._genai_client.models.generate_content(
                            model=candidate,
                            contents=contents,
                            config=types.GenerateContentConfig(**config_kwargs),
                        )
                        return resp, candidate
                    except Exception as inner_exc:
                        last_err = inner_exc
                continue

        raise RuntimeError(f"All Gemini models failed or timed out. Last error: {last_err}") from last_err

    def _parse_structured(self, response: Any, model_cls: type[BaseModel]) -> Any:
        parsed = getattr(response, "parsed", None)
        if parsed is not None:
            if isinstance(parsed, model_cls):
                return parsed
            return model_cls.model_validate(parsed)

        raw = (getattr(response, "text", None) or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.lower().startswith("json"):
                raw = raw[4:].strip()
        return model_cls.model_validate(json.loads(raw))

    # ------------------------------------------------------------------
    # Stage 1: Document Ingestion (Instant PDF + PyMuPDF/Pillow Vision)
    # ------------------------------------------------------------------
    @staticmethod
    def _compress_image_bytes(raw_bytes: bytes) -> Tuple[bytes, str]:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            img.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=82, optimize=True)
            return buf.getvalue(), "image/jpeg"

    @staticmethod
    def _render_pdf_pages_to_jpeg(pdf_bytes: bytes, max_pages: int = MAX_VISION_PDF_PAGES) -> List[bytes]:
        images: List[bytes] = []
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        try:
            for page_idx in range(min(len(doc), max_pages)):
                page = doc[page_idx]
                pix = page.get_pixmap(dpi=150, alpha=False)
                jpeg_bytes, _ = FairPlayEngine._compress_image_bytes(pix.tobytes("png"))
                images.append(jpeg_bytes)
        finally:
            doc.close()
        return images

    def extract_text_from_bytes(
        self, file_name: str, file_bytes: bytes, mode: str = "fast"
    ) -> Tuple[str, str]:
        lower_name = file_name.lower()

        if lower_name.endswith(".txt"):
            return file_bytes.decode("utf-8", errors="ignore")[:MAX_BILL_CHARS], "Text File"

        if lower_name.endswith(".pdf"):
            try:
                reader = PdfReader(io.BytesIO(file_bytes))
                chunks = [page.extract_text() or "" for page in reader.pages]
                text = "\n".join(c.strip() for c in chunks if c.strip())
                if len(text) >= 40:
                    return text[:MAX_BILL_CHARS], f"PDF ({len(reader.pages)}p)"
            except Exception:
                pass

            page_images = self._render_pdf_pages_to_jpeg(file_bytes)
            if not page_images:
                raise ValueError("This PDF looks empty or unreadable. Please try a clearer file or photo.")
            parts: List[Any] = [
                "Read this bill photo/PDF carefully and transcribe ALL text verbatim: shop/company name, city, date, every line item, charges, GST/taxes, and total payable amount (keep ₹ / Rs / $ symbols). No commentary."
            ]
            for img_bytes in page_images:
                parts.append(types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"))
            resp, _ = self._generate_with_fallback(
                parts, temperature=0.0, max_output_tokens=2048, mode=mode, model=FAST_LITE_MODEL
            )
            return (resp.text or "").strip()[:MAX_BILL_CHARS], f"Photo PDF Reader ({len(page_images)}p)"

        img_bytes, mime_type = self._compress_image_bytes(file_bytes)
        parts = [
            "Read this bill photo carefully and transcribe ALL text verbatim: shop/company name, city, date, every line item, charges, GST/taxes, and total payable amount (keep ₹ / Rs / $ symbols). No commentary.",
            types.Part.from_bytes(data=img_bytes, mime_type=mime_type),
        ]
        resp, _ = self._generate_with_fallback(
            parts, temperature=0.0, max_output_tokens=2048, mode=mode, model=FAST_LITE_MODEL
        )
        return (resp.text or "").strip()[:MAX_BILL_CHARS], "Smart Photo Reader"

    # ------------------------------------------------------------------
    # Stage 2: Parallel India-First Live Web Search (Tavily)
    # ------------------------------------------------------------------
    def _tavily_search(self, query: str, source_type: str, max_results: int = 3) -> List[ResearchFinding]:
        if not self._tavily_client:
            return []
        res = self._tavily_client.search(
            query=query,
            search_depth="basic",
            max_results=max_results,
            include_answer=False,
        )
        findings: List[ResearchFinding] = []
        seen_urls = set()
        for item in res.get("results", []) or []:
            url = (item.get("url") or "").strip()
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            title = (item.get("title") or url).strip()[:120]
            snippet = " ".join((item.get("content") or "").split())[:260]
            findings.append(
                ResearchFinding(title=title, url=url, snippet=snippet, source_type=source_type)
            )
        return findings

    def _run_research_queries(
        self,
        provider_name: str,
        service_type: str,
        user_location: str,
        currency: str = "INR",
        enabled: bool = True,
    ) -> ResearchBundle:
        if not enabled:
            return ResearchBundle(
                search_status="skipped",
                note="Web lookup turned off — using quick bill-only check.",
            )
        if not self._tavily_client:
            return ResearchBundle(
                search_status="unavailable",
                note="Web search key not added yet — using built-in Indian consumer law guidance.",
            )

        loc = user_location if user_location and user_location.lower() != "unknown" else ("India" if currency == "INR" else "")
        if currency == "INR":
            market_query = f"cheaper {service_type} plans rates {loc} alternative to {provider_name} INR".strip()
            legal_query = f"India consumer protection act 2019 {service_type} {provider_name} complaint TRAI CGRF NCH 1915".strip()
        else:
            market_query = f"cheaper {service_type} plans promotions {loc} alternatives to {provider_name}".strip()
            legal_query = f"{provider_name} {service_type} consumer protection rules fee waiver {loc}".strip()

        market_findings: List[ResearchFinding] = []
        legal_findings: List[ResearchFinding] = []
        errors: List[str] = []

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_market = pool.submit(self._tavily_search, market_query, "market", 3)
            f_legal = pool.submit(self._tavily_search, legal_query, "legal", 3)
            try:
                market_findings = f_market.result(timeout=TAVILY_TIMEOUT_SEC)
            except FuturesTimeout:
                errors.append("price search timed out")
            except Exception as exc:
                errors.append(f"price search skipped ({exc.__class__.__name__})")
            try:
                legal_findings = f_legal.result(timeout=TAVILY_TIMEOUT_SEC)
            except FuturesTimeout:
                errors.append("law search timed out")
            except Exception as exc:
                errors.append(f"law search skipped ({exc.__class__.__name__})")

        if not errors:
            status = "ok"
            note = f"Found {len(market_findings)} price comparisons and {len(legal_findings)} rights links."
        elif market_findings or legal_findings:
            status = "partial"
            note = "Partial links found: " + "; ".join(errors)
        else:
            status = "unavailable"
            note = "Could not fetch live links: " + "; ".join(errors)

        return ResearchBundle(
            market_findings=market_findings,
            legal_findings=legal_findings,
            search_status=status,
            note=note,
        )

    @staticmethod
    def _sanitize_audit(audit: StructuredBillAudit, default_currency: str = "INR") -> StructuredBillAudit:
        audit.currency = (audit.currency or default_currency).upper()
        audit.bill_risk_score = max(1, min(100, int(audit.bill_risk_score)))
        audit.total_bill_amount = max(0.0, round(float(audit.total_bill_amount), 2))
        audit.estimated_savings_low = max(
            0.0, min(audit.total_bill_amount, round(float(audit.estimated_savings_low), 2))
        )
        audit.estimated_savings_high = max(
            audit.estimated_savings_low,
            min(audit.total_bill_amount, round(float(audit.estimated_savings_high), 2)),
        )
        return audit

    # ------------------------------------------------------------------
    # Stage 3: Single-Call Fast Grounded Analysis (~4-5s)
    # ------------------------------------------------------------------
    def run_combined_analysis(
        self,
        bill_text: str,
        research: ResearchBundle,
        *,
        mode: str = "fast",
        language: str = "en",
        default_currency: str = "INR",
    ) -> Tuple[StructuredBillAudit, NegotiationPlaybook, str]:
        lang_rule = LANGUAGE_INSTRUCTIONS.get(language, LANGUAGE_INSTRUCTIONS["en"])
        system_prompt = (
            "You are FairPlay Dost — a kind, smart Indian consumer helper who protects everyday people from unfair overcharges.\n"
            f"LANGUAGE RULE: {lang_rule}\n"
            f"CURRENCY RULE: Default to {default_currency} (₹ INR for Indian bills). Keep real numbers from the bill.\n"
            "INDIAN LAW RULE: Ground rights in real Indian consumer law when the bill is Indian — Consumer Protection Act 2019 (unfair trade practice / deficiency in service / above-MRP), TRAI (telecom/broadband consent & billing), SERC/CGRF (electricity tariff & meter issues), RBI Ombudsman (bank/card fees), NCH Helpline 1915 (WhatsApp 8800001915), and E-Daakhil (edaakhil.nic.in).\n"
            "Keep every sentence short, calm, respectful, and easy to understand."
        )
        market_text = "\n".join(
            f"- {f.title} ({f.url}): {f.snippet[:120]}" for f in research.market_findings
        ) or "None"
        legal_text = "\n".join(
            f"- {f.title} ({f.url}): {f.snippet[:120]}" for f in research.legal_findings
        ) or "None"

        prompt = (
            f"BILL TEXT:\n{bill_text[:MAX_BILL_CHARS]}\n\n"
            f"LIVE PRICE LINKS:\n{market_text}\n\n"
            f"LIVE LAW / RIGHTS LINKS:\n{legal_text}\n\n"
            "Return FullBillAnalysis JSON. Flag up to 5 highest-impact extra/unfair charges with a simple reason and exact 1-line what_to_say. "
            "Include 4 clear escalation_steps (end with 1915 Helpline & E-Daakhil for India). "
            "Keep whatsapp_script <=70 words, dispute_email_body <=95 words (separated by \\n\\n), phone_script <=90 words (Opening:, Proof:, Ask:, Close: separated by \\n\\n), and 2-3 objection_handlers."
        )
        resp, model_used = self._generate_with_fallback(
            prompt,
            system_instruction=system_prompt,
            schema=FullBillAnalysis,
            temperature=0.2,
            max_output_tokens=2000,
            mode=mode,
            model=DEFAULT_MODEL,
        )
        combined: FullBillAnalysis = self._parse_structured(resp, FullBillAnalysis)
        return self._sanitize_audit(combined.audit, default_currency), combined.playbook, model_used

    # ------------------------------------------------------------------
    # Full End-to-End Orchestrator
    # ------------------------------------------------------------------
    def run_pipeline(
        self,
        *,
        raw_text: Optional[str] = None,
        file_name: Optional[str] = None,
        file_bytes: Optional[bytes] = None,
        mode: str = "fast",
        language: str = "en",
        use_web_research: bool = True,
        use_cache: bool = True,
        on_progress: Optional[Callable[[str, str], None]] = None,
    ) -> AuditResult:
        def _notify(stage: str, msg: str) -> None:
            if on_progress:
                on_progress(stage, msg)

        t_start = time.perf_counter()
        timings = StageTimings()
        lang = language if language in LANGUAGES else "en"

        if file_bytes is not None and file_name:
            source_label = file_name
            content_hash = compute_content_hash(file_bytes + f"|{int(use_web_research)}|{lang}".encode())
        elif raw_text is not None:
            source_label = "Typed / Sample Bill"
            content_hash = compute_content_hash(raw_text + f"|{int(use_web_research)}|{lang}")
        else:
            raise ValueError("Please upload a bill photo/PDF or paste bill text first.")

        if use_cache:
            cached = get_cached_audit(content_hash, mode, db_path=self.db_path)
            if cached is not None:
                _notify("done", "Loaded instantly from Saved Bills (<0.05s)!")
                return cached

        # 1. Ingestion
        _notify("extract", "Reading your bill clearly...")
        t0 = time.perf_counter()
        if file_bytes is not None and file_name:
            extracted_text, extraction_method = self.extract_text_from_bytes(
                file_name, file_bytes, mode=mode
            )
        else:
            extracted_text = (raw_text or "").strip()[:MAX_BILL_CHARS]
            extraction_method = "Direct Text"
        if not extracted_text:
            raise ValueError("We could not read any text from this bill. Please try a clearer photo.")
        timings.extract_ms = int((time.perf_counter() - t0) * 1000)

        hints = _quick_extract_hints(extracted_text)
        default_currency = hints[3] if hints else _detect_currency_hint(extracted_text)

        # 2. Fast Parallel Tavily Lookup
        t0 = time.perf_counter()
        if use_web_research and self._tavily_client is not None:
            if hints is not None:
                _notify("research", f"Checking fair prices & Indian consumer rules for {hints[0]}...")
                research = self._run_research_queries(hints[0], hints[1], hints[2], currency=default_currency, enabled=True)
            else:
                _notify("research", "Checking Indian consumer protection rules...")
                research = self._run_research_queries("Indian bill", "consumer service", "India", currency=default_currency, enabled=True)
        else:
            research = ResearchBundle(
                search_status="skipped" if not use_web_research else "unavailable",
                note="Bill-only mode using built-in Indian consumer rights.",
            )
        timings.research_ms = int((time.perf_counter() - t0) * 1000)

        # 3. Single-Call Grounded Audit + Simple Reply Scripts
        _notify("negotiate", "Finding overcharges & writing your WhatsApp, Email & Call replies...")
        t0 = time.perf_counter()
        audit, playbook, model_used = self.run_combined_analysis(
            extracted_text,
            research,
            mode=mode,
            language=lang,
            default_currency=default_currency,
        )
        llm_ms = int((time.perf_counter() - t0) * 1000)
        timings.audit_ms = llm_ms // 2
        timings.negotiate_ms = llm_ms - timings.audit_ms
        timings.total_ms = int((time.perf_counter() - t_start) * 1000)

        result = AuditResult(
            file_hash=content_hash,
            source_label=source_label,
            raw_text=extracted_text,
            extraction_method=extraction_method,
            audit=audit,
            research=research,
            playbook=playbook,
            timings=timings,
            model_used=model_used,
            mode=mode,
            language=lang,
            cache_hit=False,
        )
        result.audit_id = log_audit_result(result, db_path=self.db_path)
        _notify("done", f"All done in {timings.total_ms / 1000:.2f}s!")
        return result

    # ------------------------------------------------------------------
    # Dedicated Conversational AI Helper Agent ("FairPlay Dost") — ~1s!
    # ------------------------------------------------------------------
    def ask_dost(
        self,
        question: str,
        *,
        chat_history: Optional[List[Dict[str, str]]] = None,
        active_result: Optional[AuditResult] = None,
        language: str = "en",
    ) -> Tuple[str, int]:
        """Friendly multi-turn Indian consumer rights helper answering doubts in ~1 second."""
        t0 = time.perf_counter()
        lang_rule = LANGUAGE_INSTRUCTIONS.get(language, LANGUAGE_INSTRUCTIONS["en"])

        system_prompt = (
            "You are FairPlay Dost — a warm, reassuring, super-helpful Indian AI friend who helps everyday people "
            "understand bills, catch overcharges, know their Indian consumer rights, and reply politely with confidence.\n"
            f"LANGUAGE RULE: {lang_rule}\n"
            "STYLE: Short friendly paragraphs or 2-4 crisp bullet points (under 140 words). Zero confusing legal jargon. "
            "Mention real Indian help lines when relevant: National Consumer Helpline 1915 (WhatsApp 8800001915), "
            "E-Daakhil (edaakhil.nic.in), TRAI, CGRF (electricity), or RBI Ombudsman (banks/UPI). "
            "If the user quotes something a company rep said, give them an exact short reply they can copy-paste!"
        )

        context_block = ""
        if active_result is not None:
            a = active_result.audit
            sources = "\n".join(
                f"- {f.title} ({f.url})"
                for f in (active_result.research.market_findings + active_result.research.legal_findings)[:4]
            ) or "None"
            context_block = (
                f"\nCURRENT BILL CONTEXT:\n"
                f"Provider: {a.provider_name} | Service: {a.service_type} | City: {a.user_location}\n"
                f"Total: {format_currency(a.total_bill_amount, a.currency)} | "
                f"Can Save: {format_currency(a.estimated_savings_low, a.currency)}–{format_currency(a.estimated_savings_high, a.currency)}\n"
                f"Flagged Items: {', '.join(f'{i.item_name} ({format_currency(i.cost, a.currency)})' for i in a.targeted_anomalies)}\n"
                f"Sources:\n{sources}\n"
            )

        history_lines = []
        for turn in (chat_history or [])[-6:]:
            role = "User" if turn.get("role") == "user" else "Dost"
            history_lines.append(f"{role}: {turn.get('content', '')[:400]}")
        hist_text = "\n".join(history_lines)

        prompt = (
            f"{context_block}\n"
            f"{'RECENT CHAT:\n' + hist_text + '\n\n' if hist_text else ''}"
            f"USER ASKS: {question.strip()}"
        )

        resp, _ = self._generate_with_fallback(
            prompt,
            system_instruction=system_prompt,
            temperature=0.35,
            max_output_tokens=500,
            mode="fast",
            model=FAST_LITE_MODEL,
        )
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return (resp.text or "").strip(), elapsed_ms

    def ask_followup(self, result: AuditResult, question: str) -> Tuple[str, int]:
        """Backwards-compatible wrapper pointing to ask_dost."""
        return self.ask_dost(question, active_result=result, language=result.language)


if __name__ == "__main__":
    print("\n=== FairPlay AI India-First Benchmark (INR + Indian Law) ===\n")
    sample = SAMPLE_BILLS["airtel_wifi"]["text"]
    engine = FairPlayEngine()
    res = engine.run_pipeline(
        raw_text=sample,
        use_cache=False,
        language="en",
        on_progress=lambda stage, msg: print(f"[{stage:>9}] {msg}"),
    )
    print(f"\nDone in {res.timings.total_ms / 1000:.2f}s (model: {res.model_used})")
    print(f"Currency: {res.audit.currency} | Bill: {format_currency(res.audit.total_bill_amount, res.audit.currency)}")
    print(f"Savings: {format_currency(res.audit.estimated_savings_low, res.audit.currency)} - "
          f"{format_currency(res.audit.estimated_savings_high, res.audit.currency)}")
    print(f"\nIndian Law Basis: {res.playbook.indian_law_basis}")
    print(f"\nWhatsApp Script:\n{res.playbook.whatsapp_script}")
