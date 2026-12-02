"""Local JSONL traces. Questions are private runtime data, not repo fixtures."""
import json
from datetime import datetime, timezone
from uuid import uuid4

from .config import TRACE_DIR


def hit_record(hit, rank):
    return {"rank": rank, "citation": hit.citation(), "fragment_id": hit.fragment_id, "source_url": hit.source_url(),
            "score": hit.score, "bm25": hit.bm25, "cosine": hit.cosine,
            "cross_score": hit.cross_score}


def write_trace(record, directory=None):
    directory = directory or TRACE_DIR
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    identifier = uuid4().hex
    record = {"id": identifier, "timestamp": datetime.now(timezone.utc).isoformat(), **record}
    # A single append per request; no credentials or raw API response.
    import os
    fd = os.open(directory / "queries.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
    return identifier


def show_trace(identifier, directory=None):
    path = (directory or TRACE_DIR) / "queries.jsonl"
    if path.exists():
        with path.open() as file:
            for line in file:
                row = json.loads(line)
                if row["id"] == identifier:
                    print(json.dumps(row, indent=2, ensure_ascii=False))
                    return True
    print("Trace not found.")
    return False
