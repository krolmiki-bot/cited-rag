# Design decisions

| Decision | Rationale and trade-off | Evidence in code |
|---|---|---|
| Fuse ranks with RRF | BM25 and cosine scores are not directly comparable; rank fusion avoids arbitrary scale conversion but discards score gaps. | `cited_rag/retrieve.py` |
| Gate on raw evidence scores | A ranking always has a winner even without sufficient evidence; raw scores support mode-specific thresholds but do not prove entailment. | `cited_rag/gate.py`, `cited_rag/config.py` |
| Rerank only the first 20 candidates | Joint query/passage scoring costs CPU; bounding the pool limits work but cannot recover missed candidates. | `cited_rag/rerank.py`, `cited_rag/config.py` |
| Freeze test lines; calibrate on dev | Protect held-out measurement from tuning; changes in corpus scope require explicit benchmark review. | `tests/test_evaluate.py`, `cited_rag/calibrate.py` |
| Keep inactive metadata out of search | Repealed or omitted fragments must not become positive evidence; retain metadata for explicit inactive references. The recognition rule is heuristic. | `cited_rag/ingest.py`, `cited_rag/index.py`, `cited_rag/gate.py` |
| Attach exact citations and official source links | Readers can inspect the legal text and verify claims; citation validation alone cannot guarantee faithful generation. | `cited_rag/retrieve.py`, `cited_rag/answer.py`, `cited_rag/cli.py` |
| Fingerprint corpus and index identity | Rebuild when sources, schema or model change rather than silently reuse stale vectors. | `cited_rag/index.py` |
