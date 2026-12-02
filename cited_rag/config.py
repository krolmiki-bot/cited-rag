"""Environment-based configuration; no implicit secret-file loading."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"
os.environ.setdefault("HF_HOME", str(ROOT / ".cache/huggingface"))
os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
DB_PATH = Path(os.getenv("RAG_DB", str(ROOT / ".cache/index.sqlite")))
EMBED_MODEL = os.getenv("EMBED_MODEL", "intfloat/multilingual-e5-small")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")
TOP_K = 5
CANDIDATES = 30
RRF_K = 60
DENSE_THRESHOLD = float(os.getenv("DENSE_THRESHOLD", "0.82"))
BM25_THRESHOLD = float(os.getenv("BM25_THRESHOLD", "2.0"))
RERANK_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
RERANK_REVISION = "1427fd652930e4ba29e8149678df786c240d8825"
RERANK_CANDIDATES = 20
