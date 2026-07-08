# FairPlay AI ⚖️
### *The Autonomous Agentic Swarm Consumer Advocate & Multimodal Bill Optimizer*

FairPlay AI is an intelligent digital assembly line designed to protect everyday consumers from sneaky corporate overcharges, hidden contract terms, and expired promotional rates. 

Instead of treating AI like a simple chatbot, this project orchestrates a **Multi-Agent Swarm** using **CrewAI** and **Google Gemini 1.5 Pro**. Users drag and drop an image or PDF of any statement (internet, gym, or utility bill), and a team of specialized digital workers automatically hand off the document from one to another—parsing data, scraping live competitor rates, researching consumer protection laws, and outputting actionable negotiation scripts.

---

## 🏃‍♂️ How the Swarm Assembly Line Works

FairPlay AI breaks down a highly complex problem by assigning dedicated tasks to isolated AI specialists:

1. **The Scanner (Multimodal Ingestion Layer)**
   Accepts real-world smartphone photos (JPEG/PNG) or multi-page PDFs and utilizes Vision AI to extract hidden, unstructured document text cleanly.
   
2. **The Smart Accountant (Forensic Document Auditor)**
   Takes the raw text, isolates target indicators (such as your location, provider, and total due), and formats suspicious convenience charges or rate hikes into a strict, predictive Pydantic JSON dataset.
   
3. **The Comparison Shopper (Competitive Intelligence Analyst)**
   Reads the accountant's data and instantly uses a live web-search engine (Tavily API) to find active promotional deals or cheaper competitor packages running in your specific zip code.
   
4. **The Consumer Lawyer (Consumer Rights Attorney)**
   Scours state-level utility regulations, FCC consumer protection guidelines, and standard corporate fee-waiver precedents to build legal leverage for your case.
   
5. **The Smooth Retention Negotiator (Chief Retention Negotiator)**
   Synthesizes the unfair fees, live competitor threats, and legal loopholes into two high-conversion templates: a ready-to-send dispute email and a step-by-step telephone script.
   
6. **The Vault (Persistent Analytics Ledger)**
   Automatically logs the metadata (company, date, and saved metrics) into a local SQLite database, allowing the web interface to display an interactive history dashboard.

---

## 🛠️ Tech Stack

*   **Swarm Framework:** CrewAI Core (`>=0.28.0`)
*   **Cognitive AI Brain:** Google Gemini 1.5 Pro Natively Integrated (`crewai[google-genai]`)
*   **File Preprocessors:** Pillow (PIL Image Layers) & PyPDF Reader Engines
*   **Data Validation:** Pydantic v2 (Strict Runtime Data Structure Enforcer)
*   **Agent Web Search:** Tavily Advanced Agentic Search API
*   **Database File Layer:** SQLite (Local relational logging)
*   **Web Dashboard Interface:** Streamlit Engine Framework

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

## 📂 Repository Structure

```text
fairplay_ai/
│
├── config/
│   ├── agents.yaml          # Defines AI agent roles, goals, and personalities
│   └── tasks.yaml           # Defines the step-by-step pipeline workflow
│
├── .env                     # Private environment API key configurations
├── main.py                  # Core AI engine, data schemas, and swarm orchestrator
├── app.py                   # Streamlit web dashboard interface & socket safety patch
└── fairplay_vault.db        # Automatically generated local SQLite session tracker

