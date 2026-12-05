# Architecture

ELI original identifier → official consolidated PDF → cleaned corpus text and
manifest with source URL and SHA-256 → article/subdivision fragments → SQLite
FTS5 and dense vectors (rebuilt in full or incrementally) → question routing (out-of-scope topics are refused here, before retrieval) → question retrieval → optional reranker → evidence gate
→ cited excerpts or refusal → cost limit (offline estimate against `max_usd_per_answer`; over the limit: provisions only) → optional generation and validated citations →
local trace.

| Module | Responsibility |
|---|---|
| `cited_rag/fetch_isap.py` | Resolve consolidated PDFs, extract text, maintain manifest. |
| `cited_rag/ingest.py` | Parse identifiers, chunk text, recognize inactive provisions. |
| `cited_rag/index.py` | Persist fragments and searchable vectors; full rebuild (`build_index`) or incremental update that reuses unchanged vectors (`update_index`, `index --corpus --db`). |
| `cited_rag/route.py`, `config/routing.json`, `cited_rag/route_check.py` | Rule-based routing of out-of-scope topics before retrieval; dev measurement with `make route-check`. |
| `cited_rag/embeddings.py` | Encode queries and passages. |
| `cited_rag/retrieve.py` | FTS5 BM25, cosine search, RRF, citations and source links. |
| `cited_rag/rerank.py` | Cross-encoder on a bounded candidate pool. |
| `cited_rag/gate.py` | Raw evidence thresholds and explicit inactive-provision detection. |
| `cited_rag/answer.py`, `cited_rag/llm.py`, `cited_rag/estimate.py` | Retrieval-only decision or optional generated claims with citation validation, cost accounting and the per-answer cost limit (estimate before the call). |
| `cited_rag/cli.py`, `cited_rag/trace.py` | CLI orchestration and local trace. |
| `cited_rag/evaluate.py`, `cited_rag/calibrate.py`, `cited_rag/faithfulness.py` | Retrieval ablation, dev-only calibration, optional judge. |

## Extension points

- New act: use the add-act skill; parser supports the existing consolidated
  PDF layout, not arbitrary documents. Explicit inactive-reference matching
  recognizes the original bundled acts, so extend and test that mapping before
  claiming equivalent refusal behavior for new acts.
- New out-of-scope topic: add a rule to `config/routing.json` and a dev question to `evals/routing.jsonl`; run `make route-check` and confirm no in-scope question is routed away. Do not tune on `evals/cases.jsonl`.
- New cost limit or price: change `max_usd_per_answer` and `PRICES` in `cited_rag/config.py`.
- New embedding model: implement the query/passages interface, update model
  identity and rebuild the index; validate scores and calibrate on dev.
- New retrieval mode: extend search, CLI options, gate configuration and
  evaluation variants together. Preserve the frozen test rows.
- New generation model: update the client and price configuration; measure
  coverage separately from retrieval accuracy.

Tests use synthetic embeddings and clients; actual model quality is measured
by the benchmark. Generated traces are local sensitive data, not public artifacts.
