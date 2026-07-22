import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

# API Keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

# Determine LLM Provider automatically based on available keys or configuration
# Options: "groq", "gemini", "mock"
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "").strip().lower()
if not LLM_PROVIDER:
    if GROQ_API_KEY:
        LLM_PROVIDER = "groq"
    elif GEMINI_API_KEY:
        LLM_PROVIDER = "gemini"
    else:
        LLM_PROVIDER = "mock"

# Paths
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
DB_DIR = DATA_DIR / "db"
EVAL_RESULTS_PATH = DATA_DIR / "eval_results.json"

# Create directories if they don't exist
RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_DIR.mkdir(parents=True, exist_ok=True)

# ChromaDB Settings
CHROMA_COLLECTION_NAME = "plantbrain_docs"

# Compliance Check Parameters
INSPECTION_INTERVALS_MONTHS = {
    "Compressor": 6,
    "Pump": 3,
    "Vessel": 12,
    "Valve": 6
}
