import streamlit as st
import sqlite3
import pandas as pd
import sys
from functools import wraps
from main import FairPlayEngine

# WINDOWS ASYNCIO SOCKET PATCH: Apply to Streamlit threads to prevent WinError 10054
if sys.platform == 'win32':
    from asyncio.proactor_events import _ProactorBasePipeTransport
    def silence_connection_lost(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except (ConnectionResetError, AttributeError, OSError):
                pass
        return wrapper
    _ProactorBasePipeTransport._call_connection_lost = silence_connection_lost(_ProactorBasePipeTransport._call_connection_lost)

# Page Layout Configuration
st.set_page_config(page_title="FairPlay AI | Consumer Swarm Portal", page_icon="⚖️", layout="wide")

st.title("⚖️ FairPlay AI")
st.subheader("The Universal Consumer Advocate & Multi-Agent Swarm Optimizer")
st.markdown("---")

# Split layout interface
col1, col2 = st.columns([1, 1])

with col1:
    st.header("📄 Ingest Billing Document")
    
    # Live Drag & Drop File Upload Infrastructure
    uploaded_file = st.file_uploader(
        "Upload your actual statement invoice or contract (PDF, PNG, JPG):", 
        type=["pdf", "png", "jpg", "jpeg"]
    )
    
    if uploaded_file is not None:
        st.success(f"📁 File staged securely: {uploaded_file.name}")
        
    trigger_swarm = st.button("🚀 Spin Up Agent Swarm", use_container_width=True, disabled=(uploaded_file is None))
    if uploaded_file is None:
        st.caption("ℹ️ Please drop a real bill image or PDF statement above to activate pipeline triggers.")

with col2:
    st.header("🤖 Swarm Generation Outputs")
    
    if trigger_swarm and uploaded_file is not None:
        with st.spinner("Executing extraction layers, running competitive analysis, and mapping regulations..."):
            try:
                engine = FairPlayEngine()
                
                # 1. Perform automated structural data parsing via Multimodal Engine
                with st.status("🔍 Extracting unstructured token maps...", expanded=True) as status:
                    raw_text_payload = engine.extract_text_from_file(uploaded_file)
                    st.text_area("Parsed Text Output Context Preview:", value=raw_text_payload[:1000] + "...", height=120)
                    status.update(label="Document Text Extraction Complete!", state="complete")
                
                # 2. Run Autonomous Crew Optimization Pipeline
                final_output = engine.execute_swarm(raw_bill_payload=raw_text_payload)
                
                st.success("Swarm Execution Finalized!")
                st.markdown("### 📋 Actionable Cost-Saving Package Generated")
                st.markdown(str(final_output))
                
            except Exception as e:
                st.error(f"Swarm Pipeline Failure: {e}")
                st.info("💡 Troubleshooting tip: Verify your `.env` contains your active Google Gemini model key mappings.")

st.markdown("---")
st.header("📊 Analytical Historical Audits Ledger")

# Read historical logs directly from SQLite database file
try:
    conn = sqlite3.connect('fairplay_vault.db')
    df = pd.read_sql_query("SELECT timestamp, provider_name, service_type, total_charge FROM audit_logs ORDER BY id DESC", conn)
    conn.close()
    
    if not df.empty:
        st.dataframe(df, use_container_width=True)
    else:
        st.info("The ledger vault is currently empty. Run your first successful bill upload analysis to view logs.")
except Exception as e:
    st.caption("Awaiting initial data transactions to compile tracking matrices.")