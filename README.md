<div align="center">

<img src="assets/hero_fairplay.jpg" alt="FairPlay AI Hero Illustration" width="420" style="border-radius:18px;" />

# ⚖️ FairPlay AI

### **Don't pay extra ₹ on unfair bills.**

*An India-first, ultra-fast AI Bill Checker, Consumer Rights Guide & Conversational Helper (`FairPlay Dost`) built to spot hidden charges in seconds, explain them in simple everyday language, and write ready-to-send replies grounded in Indian consumer law.*

<p>
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Streamlit-1.58-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Streamlit" />
  <img src="https://img.shields.io/badge/Gemini-2.5%20Flash%20%2B%203.1%20Lite-4285F4?style=for-the-badge&logo=google&logoColor=white" alt="Google Gemini" />
  <img src="https://img.shields.io/badge/Tavily-Parallel%20Search-F97316?style=for-the-badge" alt="Tavily Search" />
  <img src="https://img.shields.io/badge/Currency-INR%20(%E2%82%B9)-059669?style=for-the-badge" alt="INR" />
  <img src="https://img.shields.io/badge/Languages-English%20%7C%20Hinglish%20%7C%20%E0%A4%B9%E0%A4%BF%E0%A4%82%E0%A4%A6%E0%A5%80-18181B?style=for-the-badge" alt="Multilingual" />
</p>

</div>

---

## 📸 Product Showcase

| Home — Warm Editorial Landing & 1-Click Indian Samples |
| :---: |
| <img src="assets/screenshots/home.jpg" alt="FairPlay AI Home Page" width="90%" /> |

| Check My Bill — Upload, Paste or Try Sample Bills (₹) | FairPlay Dost — Friendly AI Consumer Helper (~1.3s) |
| :---: | :---: |
| <img src="assets/screenshots/check_bill.png" alt="Check My Bill Page" width="100%" /> | <img src="assets/screenshots/ask_dost.jpg" alt="FairPlay Dost AI Chat Page" width="100%" /> |

---

## 🎯 Why FairPlay AI?

Everyday consumers in India regularly lose money to **expired broadband promos, unrequested VAS/OTT packs, duplicate diagnostic charges, wrong electricity tariffs, and above-MRP add-ons** — often because bills are confusing and legal wording feels intimidating.

FairPlay AI turns any PDF, phone photo, or pasted bill text into:
1. **Simple overcharge cards** showing the exact extra **`₹` amount**, **why it's unfair** (plain 1-line explanation), and **one exact sentence to say**.
2. **Copy-ready replies** for **WhatsApp / SMS**, **Phone Calls**, and **Complaint Emails** — plus *If They Say No* objection responses.
3. **Real Indian consumer-law backing** (Consumer Protection Act 2019, TRAI, SERC/CGRF, RBI Ombudsman, **National Consumer Helpline `1915`**, WhatsApp **`8800001915`**, and **`edaakhil.nic.in`**).
4. **FairPlay Dost**, a dedicated multi-turn AI chat page where anyone can ask doubts freely in **Simple English**, **Easy Hinglish**, or **हिंदी**.

---

## ⚡ Performance Engineering (6–10+ min → ~5s!)

This rebuild solved the original sequential CrewAI bottleneck (`max_rpm=1` forced a 60s sleep between every LLM call + multi-turn ReAct overhead):

| Metric | Before | After | Key Engineering Change |
| :--- | :---: | :---: | :--- |
| **End-to-End Bill Check** | ~6–10+ min | **`~5.16s` – `9.21s`** | Single-call grounded `FullBillAnalysis` schema (`gemini-2.5-flash`, `thinking_budget=0`) |
| **Live Web + Law Search** | Serial ReAct loops | **`~0.78s`** | Concurrent `ThreadPoolExecutor` Tavily queries with `4.5s` timeout cap |
| **FairPlay Dost Chat** | Not available | **`~1.29s`** | Dedicated `gemini-3.1-flash-lite` path with `10s` fail-fast fallback |
| **Repeat Bill Replay** | Full re-run every click | **`~2.2 ms`** | SHA-256 content-hash caching in SQLite (`<0.2s` incl. UI re-render) |
| **Scanned PDFs** | Crashed (`PIL.Image.open`) | **Fixed** | `PyMuPDF` (`fitz`) page rendering + JPEG compression + Vision OCR |
| **Deprecated Fallbacks** | `404 NOT_FOUND` | **Fixed** | Auto-redirects dead `2.0-flash` / `2.5-flash-lite` to live models |
| **UI Responsiveness** | Single cluttered page | **4 Clean Pages** | Responsive CSS Grid navbar (Desktop, Tablet, Mobile) + native `st.navigation` |

---

## 🏗️ Architecture

```mermaid
flowchart LR
    U["User<br/>PDF / Photo / Text"] --> I["Stage 1: Smart Ingest<br/>pypdf / PyMuPDF + Vision OCR"]
    I --> H["&lt;1ms Heuristic Hints<br/>Provider • Service • City • ₹"]
    H --> T1["Tavily Price Search<br/>(Parallel)"]
    H --> T2["Tavily Indian Law Search<br/>(Parallel)"]
    T1 --> L["Stage 2: Single-Call Grounded LLM<br/>Gemini 2.5 Flash (thinking_budget=0)"]
    T2 --> L
    I --> L
    L --> O["Simple Audit + ₹ Savings<br/>WhatsApp • Call • Email • 1915 Ladder"]
    O --> D["SQLite Vault &amp; SHA-256 Cache<br/>(~2ms Instant Replay)"]
    O --> C["FairPlay Dost Chat<br/>Gemini 3.1 Flash Lite (~1.3s)"]
```

---

## ✨ Key Features

- **🇮🇳 India-First (`₹ INR` by Default):** Authentic Indian number formatting (`₹1,25,000`, `₹1,849`), auto-detecting `$ USD` if a dollar statement is uploaded.
- **🗣️ 3 Everyday Language Modes:** Switch anytime between **Simple English**, **Easy Hinglish**, and **हिंदी (Hindi)** across bill audits, scripts, and Dost AI chat.
- **🎬 4 Built-In Indian Demo Scenarios:**
  - `📶 Airtel Xstream Fiber` — Indiranagar, Bengaluru (`₹1,849`)
  - `⚡ MSEDCL Electricity Bill` — Kothrud, Pune (`₹4,820`)
  - `📱 Vi Postpaid Mobile` — Andheri West, Mumbai (`₹1,197`)
  - `🏥 CityCare Clinic / Hospital` — Saket, Delhi (`₹6,450`)
- **⚖️ Grounded Indian Consumer Rights & Complaint Ladder:**
  1. Call or WhatsApp the provider directly using the generated script.
  2. Email the Nodal / Grievance Officer for written record.
  3. Call **National Consumer Helpline `1915`** or WhatsApp **`8800001915`**.
  4. File online at **[E-Daakhil](https://edaakhil.nic.in)**.
- **💬 Dedicated FairPlay Dost Page:** Multi-turn AI chat with custom avatar, bill awareness, and one-tap starter prompts in English, Hinglish, and Hindi.
- **📱 Responsive Multi-Page UI:** Built with deterministic **CSS Grid** top navigation, clean editorial aesthetics, no sidebar clutter, and smooth layouts across **Desktop**, **Tablet**, and **Mobile**.
- **🗂️ Searchable Saved Bills Vault:** Card-based SQLite history with `Open Bill`, `Ask Dost`, `Delete`, `Clear All`, and downloadable `.md` / `.json` reports.

---

## 🚀 Quickstart

### 1. Clone the repository
```bash
git clone https://github.com/Mayannkk24/FairPlay-Engine.git
cd FairPlay-Engine
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure environment variables
Copy `.env.example` to `.env` and add your keys:
```bash
cp .env.example .env
```

| Variable | Required | Description |
| :--- | :---: | :--- |
| `GEMINI_API_KEY` | **Yes** | Google Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey) |
| `TAVILY_API_KEY` | Recommended | Live price & Indian consumer-law search from [Tavily](https://tavily.com/) (gracefully falls back to built-in Indian law rules if omitted) |
| `GEMINI_MODEL` | Optional | Model override (defaults to `gemini-2.5-flash` for audits & `gemini-3.1-flash-lite` for Dost chat) |

### 4. Run the app
```bash
streamlit run app.py
```

### 5. Run offline smoke tests
```bash
python tests/test_smoke.py
```

---

## 📂 Project Structure

```text
FairPlay-Engine/
├── .streamlit/
│   └── config.toml             # Warm editorial light theme
├── assets/
│   ├── hero_fairplay.jpg       # Custom editorial hero illustration
│   ├── sathi_helper.jpg        # Custom FairPlay Dost avatar
│   └── screenshots/            # App screenshots used in README
│       ├── home.jpg
│       ├── check_bill.png
│       └── ask_dost.jpg
├── config/
│   ├── agents.yaml             # India-first agent personas
│   └── tasks.yaml              # Structured prompt templates
├── pages/
│   ├── home.py                 # Landing page, 01/02/03 steps & Indian demos
│   ├── check_bill.py           # Upload/Paste/Sample audit & ₹ savings dashboard
│   ├── ask_ai.py               # FairPlay Dost multi-turn AI chat helper
│   └── history.py              # Saved Bills card vault (Open / Ask / Delete)
├── tests/
│   └── test_smoke.py           # Offline unit, DB migration, PDF & syntax tests
├── .env.example                # Safe environment configuration template
├── app.py                      # Multi-page Streamlit router
├── main.py                     # Fast Gemini + Tavily engine & SQLite cache
├── ui_components.py            # Responsive CSS Grid navbar & design system
└── requirements.txt            # Lean production dependencies
```

---

## 🛠️ Tech Stack

- **AI / LLM:** Google Gemini (`google-genai` SDK — `gemini-2.5-flash` & `gemini-3.1-flash-lite`)
- **Live Search:** Tavily (`tavily-python`) via concurrent `ThreadPoolExecutor`
- **Document & Vision Parsing:** `PyMuPDF` (`fitz`), `pypdf`, `Pillow`
- **Validation:** `pydantic` v2 structured schemas
- **Persistence & Caching:** SQLite with automatic schema migration & SHA-256 content cache
- **Frontend & Charts:** `streamlit` (multi-page `st.navigation`), `altair`, `pandas`

---
 ## Quick Execution Steps
 
 # 1. Clone & Navigate
git clone [https://github.com/your-username/FairPlay-Engine.git](https://github.com/your-username/FairPlay-Engine.git)
cd FairPlay-Engine

# 2. Virtual Environment Setup (Windows)
python -m venv venv
.\venv\Scripts\activate

# 2. Virtual Environment Setup (macOS/Linux)
# python3 -m venv venv && source venv/bin/activate

# 3. Dependencies & App Launch
pip install -r requirements.txt
streamlit run app.py

## Local Environment Schema (.env)
GEMINI_API_KEY=your_gemini_api_key_here
TAVILY_API_KEY=your_tavily_api_key_here
OPENAI_MODEL_NAME=gemini/gemini-1.5-pro
OPENAI_API_KEY=mock-key-to-pass-internal-framework-validation

<div align="center">

<sub><b>Disclaimer:</b> FairPlay AI provides informational guidance based on Indian consumer rights and is not formal legal or financial advice. For official complaints, contact the National Consumer Helpline at <b>1915</b> or visit <b>edaakhil.nic.in</b>.</sub>

</div>
