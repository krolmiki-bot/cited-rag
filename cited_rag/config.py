"""Environment-based configuration; no implicit secret-file loading."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"
ROUTING_CONFIG = ROOT / "config/routing.json"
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
RERANK_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
RERANK_REVISION = "1427fd652930e4ba29e8149678df786c240d8825"
RERANK_CANDIDATES = 20

# Fitted on dev only; see evals/calibration.md.
REFUSAL_GATES = {
    "bm25": {"operator": "and", "thresholds": {"bm25": 5.779603}},
    "dense": {"operator": "and", "thresholds": {"cosine": 0.852289}},
    # The permissive BM25 cutoff requires lexical evidence to exist, rather
    # than imposing an additional magnitude constraint.
    "hybrid": {"operator": "and", "thresholds": {"bm25": -1e9, "cosine": 0.850739}},
    "hybrid+rerank": {"operator": "and", "thresholds": {"cross_score": -1.066176}},
}

# Standard synchronous API, uncached text tokens, USD per million.
PRICE_CHECKED = "2026-12-02"
PRICE_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
PRICES = {"claude-sonnet-4-6": {"input": 3, "output": 15}}
TRACE_DIR = ROOT / "traces"

# Offline pre-call estimate (cited_rag/estimate.py); above the limit the answer
# is the cited provisions only, with no model call. Override per run with the
# MAX_USD_PER_ANSWER environment variable.
COST_LIMITS = {"max_usd_per_answer": float(os.getenv("MAX_USD_PER_ANSWER", "0.05"))}
