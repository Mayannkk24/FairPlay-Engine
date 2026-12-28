"""Ask Dost Page — Dedicated Friendly AI Consumer Rights Helper (Multi-turn, ~1s)."""

from __future__ import annotations

import streamlit as st

from main import LANGUAGES, format_currency
from ui_components import SATHI_IMG_PATH, active_bill_pill, esc, get_engine, image_to_data_uri

engine = get_engine()
lang = st.session_state.get("language", "en")
active_res = st.session_state.get("active_result")
avatar_uri = image_to_data_uri(str(SATHI_IMG_PATH))

# Friendly Hero Header with Custom Character Avatar
avatar_html = (
    f'<img src="{avatar_uri}" class="fp-avatar-ring" alt="FairPlay Dost"/>'
    if avatar_uri
    else '<div style="font-size:2.8rem;">🤝</div>'
)
bill_context_badge = active_bill_pill(active_res)

st.markdown(
    f"""
    <div class="fp-dost-header fp-fade">
        {avatar_html}
        <div>
            <h1 style="margin:0; font-size:1.75rem;">Talk to FairPlay Dost 👋</h1>
            <div style="font-size:0.93rem; color:#52525B; margin:0.15rem 0 0.45rem 0;">
                Ask any doubt about your bill, extra charges, or Indian consumer law — I reply fast in <b>{esc(LANGUAGES[lang])}</b>.
            </div>
            <span class="fp-chip fp-chip-dark">{esc(bill_context_badge)}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Language-adapted one-tap friendly starter chips
STARTERS = {
    "en": [
        "They said the fee is mandatory. What do I reply?",
        "How do I file a free complaint on 1915?",
        "Write a polite 3-line WhatsApp message",
        "Shopkeeper charged above MRP. What are my rights?",
    ],
    "hinglish": [
        "Unhone bola charge mandatory hai, kya reply karoon?",
        "1915 helpline pe complaint kaise karoon?",
        "Chhota WhatsApp message likh do bill kam karne ke liye",
        "MRP se zyada paisa liya — mera right kya hai?",
    ],
    "hi": [
        "उन्होंने कहा ये चार्ज ज़रूरी है, अब क्या बोलूँ?",
        "1915 पर मुफ़्त शिकायत कैसे दर्ज करूँ?",
        "व्हाट्सऐप पर भेजने के लिए छोटा मैसेज लिख दो",
        "MRP से ज़्यादा पैसे लिए हैं, मेरा अधिकार क्या है?",
    ],
}

c_chips = st.columns(2, gap="small")
for idx, chip_text in enumerate(STARTERS.get(lang, STARTERS["en"])):
    with c_chips[idx % 2]:
        if st.button(f"💡 {chip_text}", key=f"dost_chip_{lang}_{idx}", width="stretch", disabled=not engine.has_gemini):
            st.session_state.dost_pending_prompt = chip_text

# Controls strip
ctrl1, ctrl2 = st.columns([3, 1])
with ctrl2:
    if st.session_state.dost_messages:
        if st.button("🧹 Clear Chat", width="stretch"):
            st.session_state.dost_messages = []
            st.rerun()

# Render Conversation History
if not st.session_state.dost_messages:
    welcome_map = {
        "en": "Namaste! Tell me what happened — you can paste a message from the company, ask why a charge looks unfair, or ask how to complain safely in India.",
        "hinglish": "Namaste dost! Batao kya hua — company ka reply paste karo, ya puchho kisi bill charge ke baare mein. Main simple bhasha mein help karunga!",
        "hi": "नमस्ते दोस्त! बताइए क्या हुआ — आप कंपनी का मैसेज यहाँ पेस्ट कर सकते हैं या अपने बिल और भारतीय उपभोक्ता अधिकार के बारे में कोई भी सवाल पूछ सकते हैं।",
    }
    with st.chat_message("assistant", avatar=str(SATHI_IMG_PATH) if SATHI_IMG_PATH.exists() else "🤝"):
        st.markdown(welcome_map.get(lang, welcome_map["en"]))

for msg in st.session_state.dost_messages:
    avatar = (str(SATHI_IMG_PATH) if SATHI_IMG_PATH.exists() else "🤝") if msg["role"] == "assistant" else "🧑"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("ms"):
            st.caption(f"⚡ {msg['ms'] / 1000:.2f}s")

# Input bar
typed_prompt = st.chat_input(
    "Ask in English, Hinglish, or Hindi — e.g. 'They refused my refund, what next?'",
    disabled=not engine.has_gemini,
)
user_prompt = st.session_state.dost_pending_prompt or typed_prompt
st.session_state.dost_pending_prompt = None

if user_prompt:
    st.session_state.dost_messages.append({"role": "user", "content": user_prompt})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(user_prompt)

    with st.chat_message("assistant", avatar=str(SATHI_IMG_PATH) if SATHI_IMG_PATH.exists() else "🤝"):
        with st.spinner("Dost is thinking..."):
            try:
                reply, elapsed_ms = engine.ask_dost(
                    user_prompt,
                    chat_history=st.session_state.dost_messages[:-1],
                    active_result=active_res,
                    language=lang,
                )
                st.markdown(reply)
                st.caption(f"⚡ {elapsed_ms / 1000:.2f}s")
                st.session_state.dost_messages.append(
                    {"role": "assistant", "content": reply, "ms": elapsed_ms}
                )
            except Exception as exc:
                st.error(f"Could not reply right now: {exc}")

if not engine.has_gemini:
    st.warning("Add `GEMINI_API_KEY` in `.env` to chat with FairPlay Dost.")
