from pathlib import Path
import os


BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT_DIR / ".env")
    load_dotenv(BACKEND_DIR / ".env")
except Exception:
    pass

DATA_DIR = BACKEND_DIR / "data"
DB_PATH = Path(os.getenv("APLAYER_DB_PATH", DATA_DIR / "aplayer_agent.db"))
CHROMA_PATH = Path(os.getenv("APLAYER_CHROMA_PATH", DATA_DIR / "chroma"))
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").strip().lower()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
AWS_REGION = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
BEDROCK_MODEL_ID = os.getenv(
    "BEDROCK_MODEL_ID",
    "anthropic.claude-3-5-sonnet-20241022-v2:0",
)


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


SEED_MOCK_DATA = _env_bool("SEED_MOCK_DATA", False)

# External APlayer agent API
APLAYER_AGENT_URL = os.getenv(
    "APLAYER_AGENT_URL",
    "https://jbqljzsfl5o72rqhgxfrmlkcj40qmpzw.lambda-url.us-east-1.on.aws/agent/APlayer/send_message",
)
APLAYER_USER_ID = os.getenv("APLAYER_USER_ID", "")
APLAYER_API_KEY = os.getenv("APLAYER_API_KEY", "")
