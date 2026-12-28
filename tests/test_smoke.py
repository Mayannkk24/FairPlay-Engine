"""Offline smoke & regression tests for India-first FairPlay AI."""

from __future__ import annotations

import io
import py_compile
import sqlite3
import sys
import tempfile
from pathlib import Path

import fitz
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import main


def test_inr_formatting_and_hints():
    assert main.format_currency(1849, "INR") == "₹1,849"
    assert main.format_currency(125000, "INR") == "₹1,25,000"
    assert main.format_currency(49.5, "INR") == "₹49.50"
    assert main.format_currency(146.49, "USD") == "$146.49"

    assert main.resolve_model_name("gemini/gemini-2.5-flash") == "gemini-2.5-flash"
    assert main.resolve_model_name("models/gemini-2.0-flash") == main.DEFAULT_MODEL
    assert main.resolve_model_name("gemini-2.5-flash-lite") == main.DEFAULT_MODEL
    assert main._quick_extract_hints("AIRTEL XSTREAM FIBER Bengaluru ₹1,849") == (
        "Airtel",
        "Broadband Internet",
        "Bengaluru, India",
        "INR",
    )


def test_image_compression_and_pdf_render():
    img = Image.new("RGBA", (2400, 1200), (249, 115, 22, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    compressed, mime = main.FairPlayEngine._compress_image_bytes(buf.getvalue())
    assert mime == "image/jpeg"
    with Image.open(io.BytesIO(compressed)) as out_img:
        assert max(out_img.size) <= main.MAX_IMAGE_SIDE

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "AIRTEL FIBER BILL\nTotal Due: Rs. 1,849\nRouter Rental: Rs. 150\nBengaluru",
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    engine = main.FairPlayEngine(db_path=Path(tempfile.gettempdir()) / "fp_inr_pdf.db")
    text, method = engine.extract_text_from_bytes("bill.pdf", pdf_bytes)
    assert "1,849" in text
    assert method.startswith("PDF")
    rendered = main.FairPlayEngine._render_pdf_pages_to_jpeg(pdf_bytes)
    assert len(rendered) == 1


def test_legacy_db_migration_cache_and_crud():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "legacy.db"
        conn = sqlite3.connect(str(db_path))
        conn.execute(
            """
            CREATE TABLE audit_logs (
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
        conn.commit()
        conn.close()

        main.init_database(db_path)

        sample_audit = main.StructuredBillAudit(
            provider_name="Airtel Xstream Fiber",
            service_type="WiFi Broadband",
            user_location="Bengaluru, India",
            currency="INR",
            billing_period="Dec 2026",
            total_bill_amount=1849.0,
            estimated_savings_low=450.0,
            estimated_savings_high=799.0,
            bill_risk_score=84,
            executive_summary="Your bill includes an expired offer and an unrequested OTT pack.",
            targeted_anomalies=[
                main.BillItemAnomaly(
                    item_name="Unrequested OTT Pack",
                    cost=199.0,
                    severity="High",
                    category="Fake Add-On",
                    reason_for_targeting="Added without your consent SMS.",
                    what_to_say="I never agreed to this OTT pack. Please remove and refund ₹199.",
                )
            ],
        )
        sample_research = main.ResearchBundle(
            market_findings=[
                main.ResearchFinding(
                    title="JioFiber ₹999 Plan",
                    url="https://example.com/jio",
                    snippet="150 Mbps broadband plan",
                    source_type="market",
                )
            ],
            search_status="ok",
            note="ok",
        )
        sample_playbook = main.NegotiationPlaybook(
            headline="You can likely save ₹450–₹799 on this Airtel bill",
            quick_action_steps=["Send the WhatsApp message", "Ask for a refund"],
            key_leverage_points=["TRAI requires explicit consent for add-ons"],
            indian_law_basis="Protected under Consumer Protection Act 2019 and TRAI billing rules.",
            escalation_steps=[
                "Message Airtel Support",
                "Email Nodal Officer",
                "Call National Consumer Helpline 1915",
                "File online at E-Daakhil",
            ],
            whatsapp_script="Hi Airtel, please remove the ₹199 OTT pack added without my consent.",
            dispute_email_subject="Remove Extra ₹199 Charge",
            dispute_email_body="Hello Airtel Team,\n\nPlease review my bill of ₹1,849.\n\nThanks.",
            phone_script="Opening: Hi, my bill jumped to ₹1,849.\n\nAsk: Please remove the ₹199 OTT pack.",
            objection_handlers=[
                main.ObjectionHandler(
                    agent_pushback="System cannot waive it",
                    your_response="Please connect me to your supervisor or share the Nodal Officer email.",
                )
            ],
            disclaimer="Informational help only, not formal legal advice.",
        )
        result = main.AuditResult(
            file_hash="inr123",
            source_label="airtel.pdf",
            raw_text="AIRTEL ₹1,849",
            extraction_method="PDF (1p)",
            audit=sample_audit,
            research=sample_research,
            playbook=sample_playbook,
            timings=main.StageTimings(extract_ms=10, audit_ms=1500, research_ms=800, negotiate_ms=1500, total_ms=3810),
            model_used="gemini-2.5-flash",
            mode="fast",
            language="hinglish",
        )

        row_id = main.log_audit_result(result, db_path=db_path)
        cached = main.get_cached_audit("inr123", "fast", db_path=db_path)
        assert cached is not None and cached.cache_hit is True
        assert cached.audit.currency == "INR"
        assert cached.language == "hinglish"

        md = main.render_playbook_markdown(cached)
        assert "₹1,849" in md and "1915" in md

        stats = main.get_vault_stats(db_path=db_path)
        assert stats["count"] == 1 and stats["inr_savings_high"] == 799.0

        main.delete_audit_by_id(row_id, db_path=db_path)
        assert main.get_vault_stats(db_path=db_path)["count"] == 0


def test_all_pages_compile():
    files = [
        ROOT / "main.py",
        ROOT / "ui_components.py",
        ROOT / "app.py",
        ROOT / "pages" / "home.py",
        ROOT / "pages" / "check_bill.py",
        ROOT / "pages" / "ask_ai.py",
        ROOT / "pages" / "history.py",
    ]
    for f in files:
        py_compile.compile(str(f), doraise=True)


if __name__ == "__main__":
    test_inr_formatting_and_hints()
    test_image_compression_and_pdf_render()
    test_legacy_db_migration_cache_and_crud()
    test_all_pages_compile()
    print("ALL INDIA-FIRST SMOKE TESTS PASSED!")
