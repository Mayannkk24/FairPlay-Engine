"""Check My Bill Page — Simple Upload, Instant ₹ Findings & Indian Law Replies."""

from __future__ import annotations

import hashlib
from typing import Optional

import altair as alt
import pandas as pd
import streamlit as st

from main import (
    LANGUAGES,
    SAMPLE_BILLS,
    AuditResult,
    format_currency,
    render_playbook_markdown,
)
from ui_components import esc, get_engine, risk_meta, sev_badge

engine = get_engine()
pages = st.session_state["_pages"]
lang = st.session_state.get("language", "en")
use_web = st.session_state.get("use_web_research", engine.has_tavily)
use_cache = st.session_state.get("use_cache", True)


def _run_bill_check(
    *,
    raw_text: Optional[str] = None,
    file_name: Optional[str] = None,
    file_bytes: Optional[bytes] = None,
) -> None:
    box = st.status("Checking your bill — takes just a few seconds...", expanded=True)
    log_slot = box.empty()
    steps_seen: list[str] = []

    def on_progress(stage: str, msg: str) -> None:
        icons = {"extract": "📄", "research": "🔎", "negotiate": "✍️", "done": "✅"}
        steps_seen.append(f"{icons.get(stage, '•')} {msg}")
        log_slot.markdown("  \n".join(steps_seen))

    try:
        result = engine.run_pipeline(
            raw_text=raw_text,
            file_name=file_name,
            file_bytes=file_bytes,
            mode="fast",
            language=lang,
            use_web_research=use_web,
            use_cache=use_cache,
            on_progress=on_progress,
        )
        st.session_state.active_result = result
        label = (
            "⚡ Loaded instantly from Saved Bills!"
            if result.cache_hit
            else f"✅ Done in {result.timings.total_ms / 1000:.2f}s — see your savings below!"
        )
        box.update(label=label, state="complete", expanded=False)
    except Exception as exc:
        box.update(label="Could not finish checking", state="error", expanded=True)
        st.error(f"Oops! {exc}")


# Header
st.markdown(
    f"""
    <div class="fp-fade" style="display:flex; justify-content:space-between; align-items:flex-end; flex-wrap:wrap; gap:0.5rem; margin-bottom:0.8rem;">
        <div>
            <h1 style="margin:0; font-size:2rem;">Check My Bill 🔍</h1>
            <div style="color:#52525B; font-size:0.95rem;">
                Upload a photo, PDF, or paste bill text — explained simply in <b>{esc(LANGUAGES[lang])}</b>.
            </div>
        </div>
        <div class="fp-latency-pill">⚡ Fast Mode • ~5s live • &lt;0.1s saved</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Auto-run sample clicked from Home page
if st.session_state.get("pending_sample_key"):
    key = st.session_state.pending_sample_key
    st.session_state.pending_sample_key = None
    _run_bill_check(raw_text=SAMPLE_BILLS[key]["text"])

# Simple 3-Tab Input Card (short labels fit cleanly on every phone screen!)
t_up, t_paste, t_sample = st.tabs(["📸 Upload", "📝 Paste", "⚡ Examples"])

with t_up:
    c1, c2 = st.columns([2.2, 1], vertical_alignment="center")
    with c1:
        uploaded = st.file_uploader(
            "Take a clear photo or upload PDF (JPG, PNG, WEBP, PDF, TXT)",
            type=["pdf", "png", "jpg", "jpeg", "webp", "txt"],
            help="Works for printed bills, PDF statements, and phone camera photos.",
        )
    with c2:
        run_up = st.button(
            "✨ Find Extra Charges",
            type="primary",
            width="stretch",
            disabled=(uploaded is None or not engine.has_gemini),
        )
    if uploaded is not None:
        raw_bytes = uploaded.getvalue()
        short_id = hashlib.sha256(raw_bytes).hexdigest()[:8]
        st.caption(f"Ready to read: **{uploaded.name}** ({len(raw_bytes) / 1024:.1f} KB • `{short_id}`)")
        if run_up:
            _run_bill_check(file_name=uploaded.name, file_bytes=raw_bytes)

with t_paste:
    pasted = st.text_area(
        "Paste your bill message, SMS, or invoice details",
        value=st.session_state.pasted_bill_text,
        height=130,
        placeholder="Example: Airtel WiFi bill ₹1,849. Router rental ₹150, OTT pack ₹199 not requested, Late fee ₹100...",
    )
    st.session_state.pasted_bill_text = pasted
    if st.button(
        "✨ Check This Text",
        type="primary",
        disabled=(len(pasted.strip()) < 15 or not engine.has_gemini),
    ):
        _run_bill_check(raw_text=pasted)

with t_sample:
    st.caption("Tap any sample Indian bill below to test instantly:")
    scols = st.columns(4)
    for col, (key, meta) in zip(scols, SAMPLE_BILLS.items()):
        with col:
            if st.button(
                f"{meta['emoji']} {meta['title']} ({meta['amount']})",
                key=f"chk_sample_{key}",
                width="stretch",
                disabled=not engine.has_gemini,
            ):
                _run_bill_check(raw_text=meta["text"])

# --- Results Section ---
result: Optional[AuditResult] = st.session_state.active_result

if result is not None:
    a = result.audit
    p = result.playbook
    t = result.timings
    cur = a.currency

    st.divider()

    # Savings Win Banner
    speed_txt = "⚡ Instant saved replay" if result.cache_hit else f"⏱ Checked in {t.total_ms / 1000:.2f}s"
    st.markdown(
        f"""
        <div class="fp-win-banner fp-fade">
            <div class="fp-win-title">🎉 {esc(p.headline)}</div>
            <div class="fp-win-meta">
                <b>{esc(a.provider_name)}</b> • {esc(a.service_type)} • {esc(a.user_location)} • {esc(speed_txt)}
                • Language: {esc(LANGUAGES.get(result.language, 'Simple English'))}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 4 Friendly KPI Cards
    k1, k2, k3, k4 = st.columns(4, gap="medium")
    with k1:
        st.markdown(
            f"""
            <div class="fp-card fp-fade-1">
                <div class="fp-kpi-label">Your Bill</div>
                <div class="fp-kpi-value">{esc(format_currency(a.total_bill_amount, cur))}</div>
                <div class="fp-kpi-sub">{esc(a.billing_period)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f"""
            <div class="fp-card fp-card-mint fp-fade-1">
                <div class="fp-kpi-label">You Can Likely Save</div>
                <div class="fp-kpi-value fp-val-green">{esc(format_currency(a.estimated_savings_low, cur))}–{esc(format_currency(a.estimated_savings_high, cur))}</div>
                <div class="fp-kpi-sub">Up to {esc(format_currency(a.estimated_savings_high * 12, cur))} / year</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k3:
        extra_sum = sum(i.cost for i in a.targeted_anomalies)
        st.markdown(
            f"""
            <div class="fp-card fp-fade-1">
                <div class="fp-kpi-label">Extra Charges Spotted</div>
                <div class="fp-kpi-value">{len(a.targeted_anomalies)} items</div>
                <div class="fp-kpi-sub">Total flagged: {esc(format_currency(extra_sum, cur))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with k4:
        r_cls, r_lbl = risk_meta(a.bill_risk_score)
        st.markdown(
            f"""
            <div class="fp-card fp-fade-1">
                <div class="fp-kpi-label">Overcharge Score</div>
                <div class="fp-kpi-value {r_cls}">{a.bill_risk_score}/100</div>
                <div class="fp-kpi-sub">{esc(r_lbl)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")

    # Quick Action Jump Row
    ja1, ja2, ja3 = st.columns([1.3, 1.1, 1.1])
    with ja1:
        if st.button("💬 Have a doubt? Ask Dost AI →", type="primary", width="stretch"):
            st.switch_page(pages["dost"])
    with ja2:
        safe_name = "".join(c if c.isalnum() else "_" for c in a.provider_name).strip("_") or "bill"
        st.download_button(
            "⬇ Save Report (.md)",
            data=render_playbook_markdown(result),
            file_name=f"fairplay_{safe_name}.md",
            mime="text/markdown",
            width="stretch",
        )
    with ja3:
        st.download_button(
            "⬇ Save Data (.json)",
            data=result.model_dump_json(indent=2),
            file_name=f"fairplay_{safe_name}.json",
            mime="application/json",
            width="stretch",
        )

    st.write("")

    # 3 Focused Result Tabs (short labels fit cleanly on every phone screen!)
    rt_where, rt_reply, rt_links = st.tabs(
        ["🔎 Overcharges", "💬 How to Reply", "🌐 Proof & Law"]
    )

    with rt_where:
        wl, wr = st.columns([1.28, 1], gap="large")
        with wl:
            st.markdown("#### Simple Summary")
            st.write(a.executive_summary)

            st.markdown("#### What To Do First")
            for idx, step in enumerate(p.quick_action_steps, 1):
                st.markdown(f"**{idx}.** {step}")

        with wr:
            st.markdown("#### Your Bill vs. Fair Bill")
            fair_mid = max(0.0, a.total_bill_amount - ((a.estimated_savings_low + a.estimated_savings_high) / 2.0))
            fair_best = max(0.0, a.total_bill_amount - a.estimated_savings_high)
            cdf = pd.DataFrame(
                [
                    {"Bill": "What They Asked", "Amount": round(a.total_bill_amount, 2), "Color": "#F97316"},
                    {"Bill": "Fair Target", "Amount": round(fair_mid, 2), "Color": "#18181B"},
                    {"Bill": "Best-Case", "Amount": round(fair_best, 2), "Color": "#059669"},
                ]
            )
            chart = (
                alt.Chart(cdf)
                .mark_bar(cornerRadiusTopLeft=10, cornerRadiusTopRight=10, size=52)
                .encode(
                    x=alt.X("Bill:N", sort=None, axis=alt.Axis(labelAngle=0, title=None)),
                    y=alt.Y("Amount:Q", title=f"Amount ({cur})"),
                    color=alt.Color("Color:N", scale=None, legend=None),
                    tooltip=["Bill", alt.Tooltip("Amount:Q", format=",.2f")],
                )
                .properties(height=230)
                .configure_view(strokeWidth=0)
            )
            st.altair_chart(chart, width="stretch")

        st.markdown("#### Every Extra Charge Explained Simply")
        if a.targeted_anomalies:
            for item in a.targeted_anomalies:
                st.markdown(
                    f"""
                    <div class="fp-fee-card">
                        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.4rem;">
                            <div>
                                <b style="font-size:1rem;">{esc(item.item_name)}</b>
                                &nbsp;{sev_badge(item.severity)}
                                <span style="font-size:0.78rem; color:#71717A; margin-left:0.35rem;">{esc(item.category)}</span>
                            </div>
                            <div style="font-family:'Bricolage Grotesque',sans-serif; font-size:1.25rem; font-weight:800; color:#EA580C;">
                                {esc(format_currency(item.cost, cur))}
                            </div>
                        </div>
                        <div style="font-size:0.9rem; color:#3F3F46; margin-top:0.32rem;">
                            <b>Why unfair:</b> {esc(item.reason_for_targeting)}
                        </div>
                        <div class="fp-fee-say">
                            <b>Say this:</b> “{esc(item.what_to_say)}”
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            st.success("Good news — no obvious extra charges stood out on this bill!")

    with rt_reply:
        st.markdown("#### 📱 WhatsApp / SMS Message (Copy & Send)")
        st.code(p.whatsapp_script, language="text")

        r1, r2 = st.columns(2, gap="medium")
        with r1:
            st.markdown("#### 📞 Phone Call Script")
            st.code(p.phone_script, language="text")
        with r2:
            st.markdown("#### 📧 Complaint Email")
            st.text_input("Subject", value=p.dispute_email_subject, key="chk_email_subj")
            st.code(p.dispute_email_body, language="text")

        if p.objection_handlers:
            st.markdown("#### 🛡️ If They Say No — Reply Like This")
            for idx, obj in enumerate(p.objection_handlers, 1):
                with st.expander(f"If they say: “{obj.agent_pushback}”", expanded=(idx == 1)):
                    st.markdown(f"**You reply:** {obj.your_response}")

        st.markdown("#### 🇮🇳 Your Rights Under Indian Law")
        st.markdown(
            f'<div class="fp-card fp-card-butter"><div class="fp-card-text" style="color:#18181B;">{esc(p.indian_law_basis)}</div></div>',
            unsafe_allow_html=True,
        )

        if p.escalation_steps:
            st.markdown("#### 🪜 If They Don't Listen — Step-by-Step Ladder")
            for idx, step in enumerate(p.escalation_steps, 1):
                st.markdown(
                    f'<div class="fp-ladder-step"><b>Step {idx}:</b> {esc(step)}</div>',
                    unsafe_allow_html=True,
                )

        st.caption(f"ℹ️ {p.disclaimer}")

    with rt_links:
        st.caption(f"{result.research.note}")
        el, er = st.columns(2, gap="medium")
        with el:
            st.markdown("#### 💸 Fair Price & Alternative Links")
            if result.research.market_findings:
                for f in result.research.market_findings:
                    st.markdown(
                        f"""
                        <div class="fp-source-card">
                            <a href="{esc(f.url)}" target="_blank" style="font-weight:700; color:#EA580C; text-decoration:none;">{esc(f.title)} ↗</a>
                            <div style="font-size:0.84rem; color:#52525B; margin-top:0.25rem;">{esc(f.snippet)}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            else:
                st.info("No extra price links fetched for this run.")
        with er:
            st.markdown("#### 📜 Indian Law & Complaint Links")
            if result.research.legal_findings:
                for f in result.research.legal_findings:
                    st.markdown(
                        f"""
                        <div class="fp-source-card">
                            <a href="{esc(f.url)}" target="_blank" style="font-weight:700; color:#059669; text-decoration:none;">{esc(f.title)} ↗</a>
                            <div style="font-size:0.84rem; color:#52525B; margin-top:0.25rem;">{esc(f.snippet)}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            else:
                st.info("Using built-in Indian Consumer Protection Act 2019 & NCH 1915 guidance.")

        with st.expander("View exact text read from your bill"):
            st.text(result.raw_text)
        st.caption(
            f"Timing breakdown — Read: {t.extract_ms/1000:.2f}s • Live Search: {t.research_ms/1000:.2f}s • "
            f"AI Audit & Scripts: {(t.audit_ms + t.negotiate_ms)/1000:.2f}s • Total: {t.total_ms/1000:.2f}s (`{result.model_used}`)"
        )
else:
    st.info("Upload a bill above or click one of the **Sample Indian Bills** to see your ₹ savings right here.")
