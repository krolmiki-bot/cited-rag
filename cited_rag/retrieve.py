"""Lexical BM25, dense cosine, and reciprocal rank fusion."""
import re
import json
from functools import lru_cache
from dataclasses import dataclass, replace
from typing import Callable

import numpy as np

from .config import CANDIDATES, RRF_K, TOP_K, CORPUS
from .embeddings import E5

# Filter common words; otherwise a single function word would count as evidence.
STOP = set("a aby albo ale by czy do dla i ich jak jaka jakie jaki jakich jaką jakiego jakim jest jeszcze kto która który które których którego kiedy lub ma na nie o od po pod przez się tak to tego ten w we z za ze że oraz co ile gdzie".split())
TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


@lru_cache(maxsize=1)
def act_urls():
    return {entry["title"]: entry["source"] for entry in
            json.loads((CORPUS / "manifest.json").read_text())}


@dataclass(frozen=True)
class Hit:
    fragment_id: int
    source: str
    article: str
    unit: str | None
    paragraph: str | None
    text: str
    score: float
    bm25: float | None = None
    cosine: float | None = None
    cross_score: float | None = None

    def source_url(self):
        return act_urls().get(self.source)

    def citation(self):
        parts = [self.source, f"art. {self.article}"]
        if self.unit and self.paragraph:
            parts.append(f"{self.unit} {self.paragraph}")
        return "[" + ", ".join(parts) + "]"


def fts_query(question):
    tokens = dict.fromkeys(t.lower() for t in TOKEN_RE.findall(question)
                           if t.lower() not in STOP and len(t) > 2)
    return " OR ".join(f'"{token}"' for token in tokens)


def rrf(rankings, k=RRF_K):
    scores = {}
    for ranking in rankings:
        for rank, fid in enumerate(dict.fromkeys(ranking), 1):
            scores[fid] = scores.get(fid, 0.0) + 1.0 / (k + rank)
    return scores


def lexical_search(conn, question, limit=CANDIDATES):
    query = fts_query(question)
    if not query:
        return []
    rows = conn.execute(
        "SELECT rowid, -bm25(lexical) AS score FROM lexical WHERE lexical MATCH ? "
        "ORDER BY score DESC, rowid LIMIT ?", (query, limit))
    return [(row[0], row[1]) for row in rows]


def dense_search(conn, question, embedder, limit=CANDIDATES):
    rows = conn.execute("SELECT id, embedding FROM fragments WHERE repealed=0 ORDER BY id").fetchall()
    if not rows:
        return []
    matrix = np.stack([np.frombuffer(row[1], dtype="<f4") for row in rows])
    query = embedder.query(question)
    if not np.isfinite(matrix).all() or not np.isfinite(query).all():
        raise ValueError("Non-finite embedding; rebuild the index")
    scores = np.einsum("ij,j->i", matrix, query)
    order = np.argsort(-scores, kind="stable")[:limit]
    return [(rows[i][0], float(scores[i])) for i in order]


# Optional reranking preserves the original retrieval evidence scores.
Reranker = Callable[[str, list[Hit]], list[Hit]]


def search(conn, question, mode="hybrid", top_k=TOP_K, embedder=None,
           reranker: Reranker | None = None):
    if mode not in ("bm25", "dense", "hybrid"):
        raise ValueError(f"Unknown retrieval mode: {mode}")
    if reranker is not None and mode != "hybrid":
        raise ValueError("Reranking requires hybrid retrieval")
    if not question.strip() or top_k <= 0:
        return []
    lexical = dict(lexical_search(conn, question)) if mode != "dense" else {}
    dense = dict(dense_search(conn, question, embedder or E5())) if mode != "bm25" else {}
    scores = rrf([lexical, dense]) if mode == "hybrid" else (lexical or dense)
    ids = sorted(scores, key=lambda fid: (-scores[fid], fid))
    hits = []
    for fid in ids:
        row = conn.execute("SELECT * FROM fragments WHERE id=? AND repealed=0", (fid,)).fetchone()
        if row:
            hits.append(Hit(fid, row["source"], row["article"], row["unit"], row["paragraph"],
                            row["text"], scores[fid], lexical.get(fid), dense.get(fid)))
    return (reranker(question, hits) if reranker else hits)[:top_k]
