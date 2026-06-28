import os
import sys
import sqlite3
import json
from datetime import datetime
from typing import List, Optional
from functools import wraps
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from crewai import LLM, Agent, Task, Crew, Process
from crewai_tools import TavilySearchTool
from PIL import Image
import io
from pypdf import PdfReader

# WINDOWS ASYNCIO SOCKET PATCH: Prevents WinError 10054 Tracebacks globally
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

# Load local environment configuration
load_dotenv()

# ==========================================
# 1. DATABASE & PERSISTENCE LAYER
# ==========================================
def init_database():
    """Initializes a local SQLite instance for data logging and audit persistence."""
    conn = sqlite3.connect('fairplay_vault.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            provider_name TEXT,
            service_type TEXT,
            total_charge REAL,
            raw_input TEXT,
            generated_package TEXT
        )
    ''')
    conn.commit()
    conn.close()

def log_audit_session(provider: str, service: str, charge: float, raw_text: str, output_package: str):
    """Persists structured pipeline logs for analytics tracking."""
    conn = sqlite3.connect('fairplay_vault.db')
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO audit_logs (timestamp, provider_name, service_type, total_charge, raw_input, generated_package) VALUES (?, ?, ?, ?, ?, ?)",
        (datetime.utcnow().isoformat(), provider, service, charge, raw_text, output_package)
    )
    conn.commit()
    conn.close()


# ==========================================
# 2. PYDANTIC SCHEMAS FOR STRUCTURED OUTPUT
# ==========================================
class BillItemAnomaly(BaseModel):
    item_name: str = Field(..., description="The name of the targeted fee or line item.")
    cost: float = Field(..., description="The cost associated with this fee.")
    reason_for_targeting: str = Field(..., description="Why this fee is suspicious, negotiable, or high.")

class StructuredBillAudit(BaseModel):
    provider_name: str = Field(..., description="The utility or company name.")
    service_type: str = Field(..., description="E.g., Broadband Internet, Cellular, Electricity, Gym.")
    user_location: str = Field(..., description="Extracted city, state, or zip code.")
    total_bill_amount: float = Field(..., description="Total current balance due.")
    targeted_anomalies: List[BillItemAnomaly] = Field(..., description="List of specific negotiable fees.")


# ==========================================
# 3. SWARM PIPELINE ENGINE
# ==========================================
class FairPlayEngine:
    def __init__(self):
        # Initialize search infrastructure designed specifically for clean Agent parsing
        self.search_tool = TavilySearchTool()
        
        # Load configuration profiles
        self.agents_config = self._load_yaml('config/agents.yaml')
        self.tasks_config = self._load_yaml('config/tasks.yaml')
        
        # Instantiate localized persistent storage
        init_database()

    def _load_yaml(self, path: str) -> dict:
        import yaml
        with open(path, 'r') as file:
            return yaml.safe_load(file)

    def extract_text_from_file(self, uploaded_file) -> str:
        """
        Multimodal Document Parser: Handles raw text, standard multi-page PDFs, 
        and passes image binary assets directly to Gemini's Vision subsystem.
        """
        file_name = uploaded_file.name.lower()
        
        # 1. Handle Native PDF Document Content
        if file_name.endswith('.pdf'):
            try:
                pdf_reader = PdfReader(uploaded_file)
                extracted_text = ""
                for page in pdf_reader.pages:
                    text = page.extract_text()
                    if text:
                        extracted_text += text + "\n"
                if extracted_text.strip():
                    return extracted_text
            except Exception as e:
                print(f"[PDF Text Fallback] Parsing failed, dropping to Vision processing: {e}")

        # 2. Handle Multimodal Vision Processing (Images and OCR Scan Failures)
        gemini_vision = LLM(
            model=os.getenv("OPENAI_MODEL_NAME", "gemini/gemini-1.5-pro"),
            api_key=os.getenv("GEMINI_API_KEY")
        )
        
        # Open image asset via Pillow
        image = Image.open(uploaded_file)
        
        # Package and prompt model visually to extract line-item metrics
        response = gemini_vision.call(
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract all billing records, service lines, charges, company name, location data, and context verbatim from this image statement document."},
                        {"type": "image", "image": image}
                    ]
                }
            ]
        )
        return str(response)

    def execute_swarm(self, raw_bill_payload: str) -> str:
        """Orchestrates the agent swarm using dedicated Google Gemini architecture."""
        gemini_llm = LLM(
            model=os.getenv("OPENAI_MODEL_NAME", "gemini/gemini-1.5-pro"),
            api_key=os.getenv("GEMINI_API_KEY"),
            temperature=0.3
        )
        
        # Initialize Autonomous Specialists running on Gemini
        auditor = Agent(
            config=self.agents_config['document_auditor'],
            llm=gemini_llm,
            verbose=True,
            allow_delegation=False
        )
        
        researcher = Agent(
            config=self.agents_config['market_researcher'],
            llm=gemini_llm,
            tools=[self.search_tool],
            verbose=True,
            allow_delegation=False
        )
        
        detective = Agent(
            config=self.agents_config['fine_print_detective'],
            llm=gemini_llm,
            tools=[self.search_tool],
            verbose=True,
            allow_delegation=False
        )
        
        negotiator = Agent(
            config=self.agents_config['negotiator_agent'],
            llm=gemini_llm,
            verbose=True,
            allow_delegation=False
        )

        # Initialize Sequential Pipeline Tasks
        audit_task = Task(
            config=self.tasks_config['audit_task'],
            agent=auditor,
            output_json=StructuredBillAudit # Enforces strict output validation schema
        )
        
        research_task = Task(
            config=self.tasks_config['research_task'],
            agent=researcher
        )
        
        legal_task = Task(
            config=self.tasks_config['legal_lookup_task'],
            agent=detective
        )
        
        negotiation_task = Task(
            config=self.tasks_config['negotiation_strategy_task'],
            agent=negotiator,
            human_in_the_loop=False 
        )

        # Assemble Swarm Architecture
        fairplay_crew = Crew(
            agents=[auditor, researcher, detective, negotiator],
            tasks=[audit_task, research_task, legal_task, negotiation_task],
            process=Process.sequential,
            verbose=True
        )

        # Kickoff the swarm
        execution_context = {'bill_text': raw_bill_payload}
        raw_result = fairplay_crew.kickoff(inputs=execution_context)
        
        # Safe extraction of structured parameters from Task 1 for database tracking
        try:
            structured_audit = audit_task.output.json_dict
            log_audit_session(
                provider=structured_audit.get('provider_name', 'Unknown'),
                service=structured_audit.get('service_type', 'Unknown'),
                charge=float(structured_audit.get('total_bill_amount', 0.0)),
                raw_input=raw_bill_payload,
                output_package=str(raw_result)
            )
        except Exception as e:
            print(f"[Telemetry Warning] Session logging bypass triggered: {e}")

        return raw_result

if __name__ == "__main__":
    print("\n=======================================================")
    print("      LAUNCHING PRODUCTION FAIRPLAY AI AGENT SWARM     ")
    print("=======================================================\n")
    
    sample_utility_document = "CHARTER COMMUNICATIONS / SPECTRUM CO. Total balance due: $146.49 Los Angeles, CA"
    engine = FairPlayEngine()
    final_cost_saving_packet = engine.execute_swarm(raw_bill_payload=sample_utility_document)
    print(final_cost_saving_packet)