"""Configuration for CareGuide AI. Stdlib only — no external dependencies."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_BASE_DIR = ROOT / "knowledge_base"
STATIC_DIR = ROOT / "static"


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader so we don't need python-dotenv."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


_load_dotenv()

# --- LLM (Groq, OpenAI-compatible endpoint) ---------------------------------
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
LLM_TEMPERATURE = 0.2          # low: this is a healthcare assistant, not a creative writer
# The system prompt asks for answers under ~350 words (~470 tokens). This is headroom above
# that, not a target — completion tokens are only spent when actually generated, unlike the
# context, which is paid for on every request.
#
# Reasoning models (the gpt-oss family) bill their private reasoning against this same budget
# before writing a single visible word, so the allowance has to cover both.
LLM_MAX_TOKENS = 1500
LLM_TIMEOUT_SECONDS = 45

# --- Retrieval ---------------------------------------------------------------
# Chunks passed to the model. Retrieval accuracy is 18/18 from top_k=4 upward, so this is set
# for the model's benefit, not the retriever's: compound questions ("how do I prepare, and where
# do I go?") need two or three topics present at once. Each extra chunk costs ~225 tokens of the
# 12,000/minute budget, so the surplus is kept small.
TOP_K = 6
MIN_RELEVANCE = 0.055          # below this we treat the KB as having no answer
CHUNK_TARGET_CHARS = 1400
CHUNK_OVERLAP_CHARS = 200

# --- Server ------------------------------------------------------------------
HOST = os.environ.get("CAREGUIDE_HOST", "127.0.0.1")
PORT = int(os.environ.get("CAREGUIDE_PORT", "8000"))

ORGANIZATION = "CareConnect Health"
PRODUCT_NAME = "CareGuide AI"
PROJECT_CODE = "CCH-AI-004"
