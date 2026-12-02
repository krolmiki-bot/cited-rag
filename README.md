# Cited RAG — Polish legislation with evidence

A small CLI that searches official Polish legislation and returns the exact
article and subdivision behind each candidate answer. No paid API key needed
to build the index or inspect retrieval.

## What it does

- Searches three bundled consolidated acts, using lexical and semantic retrieval.
- Returns excerpts with article, paragraph or section identifiers; excludes repealed provisions.
- Refuses when relevance scores fall below the evidence threshold.
- Optionally sends retrieved passages to Claude for a cited Polish answer.

```mermaid
flowchart LR
    A[ELI texts] --> B[Article and subdivision parser]
    B --> C[(SQLite FTS5 and embeddings)]
    Q[Question] --> D[BM25]
    Q --> E[Cosine similarity]
    C --> D
    C --> E
    D --> F[RRF]
    E --> F
    F --> G{Evidence threshold}
    G -->|Below threshold| H[Refusal]
    G -->|Above threshold| I[Cited excerpts]
    I --> J[Optional LLM]
```

## Quickstart

Requires Python 3.11, SQLite with FTS5, and a CPU laptop. The first run
downloads the public multilingual E5-small model; the legal text is bundled.
No legal-corpus download or API key is required for the demo.

```sh
make setup
make demo
make test
make index
```

Ask a question (after setup):

```sh
.venv/bin/python -m cited_rag.cli ask "Co powinien określać statut spółdzielni?" --mode hybrid
.venv/bin/python -m cited_rag.cli ask "Co powinien określać statut spółdzielni?" --mode bm25 --retrieval-only
.venv/bin/python -m cited_rag.cli ask "Co powinien określać statut spółdzielni?" --mode dense --retrieval-only
```

The demo always uses retrieval-only mode even if a key is set. Optional
generation is enabled by setting `ANTHROPIC_API_KEY` in the shell environment
and running `ask` without `--retrieval-only`. The API is paid and receives
the question and retrieved excerpts. Set `CLAUDE_MODEL` to choose the model.
Do not put secrets in version control.

## How it works

The parser splits the legislation into articles and then numbered subdivisions
(`ust.` or `§`). Long subdivisions keep their citation across chunks. SQLite
stores metadata, an FTS5 index and normalized float32 E5 embeddings.
BM25 and cosine similarity generate independent ranked candidates; reciprocal
rank fusion (RRF) combines ranks without assuming score scales are comparable.
`--mode bm25|dense|hybrid` exposes each retrieval path. The reranker interface
is intentionally empty for a later stage. Set `EMBED_MODEL` to change the
embedding model (choose an E5-compatible encoder); a changed model or corpus
triggers reindexing. The default model revision is pinned; model weights are
not committed. After the first run, cached weights support offline operation.

The refusal threshold uses raw BM25 or cosine scores, not RRF scores (which
only reflect rank). Optional generation requests atomic claims with exact
citations and rejects malformed or unknown citation strings. This does not
prove that a claim is entailed by a cited passage.

### Corpus and rights

Consolidated texts retrieved from the official Sejm ELI API on 2026-12-02.
The bundled text files contain the legislation from the annex, excluding the
announcement and page furniture. Exact retrieval URLs and text hashes are in
[`corpus/manifest.json`](corpus/manifest.json).

- [Housing Cooperatives Act — Dz.U. 2026 poz. 889](https://api.sejm.gov.pl/eli/acts/DU/2026/889/text/T/D20260889L.pdf)
- [Cooperative Law — Dz.U. 2026 poz. 521](https://api.sejm.gov.pl/eli/acts/DU/2026/521/text/T/D20260521L.pdf)
- [Ownership of Premises Act — Dz.U. 2026 poz. 232](https://api.sejm.gov.pl/eli/acts/DU/2026/232/text/T/D20260232L.pdf)

Article 4(1) of the Polish Copyright and Related Rights Act excludes normative
acts and official drafts from copyright; verified against the [official consolidated
text, Dz.U. 2025 poz. 24](https://api.sejm.gov.pl/eli/acts/DU/2025/24/text.pdf).
The MIT license applies to the code, not the official legal texts. Refreshing
the snapshot requires `curl` and Poppler's `pdftotext`:

```sh
make fetch
make index
```

## Results

Measured on an Apple Silicon laptop (CPU, Python 3.11):
 
| Check | Observed | Reproduce |
|---|---:|---|
| Parsed fragments (searchable) | 946 (823) | `make index` |
| Index build, cached model | 8.39 s | `make index` |
| Demo with warm index and model | 3.30 s | `time make demo` |
| Demo evidence decisions | 3 candidates found, 1 refusal | `make demo` |
| Offline unit/integration tests | 7 passed | `make test` |

Timings vary with hardware and cache state. The demo queries are illustrative,
not an accuracy benchmark. Accuracy metrics, labeled evaluation, reranking and
ablation are planned for the next stage.

## Limits

- A snapshot is not necessarily today's law: amendments after consolidation,
  transitional provisions outside the annex and other acts are not included.
- PDF layout extraction is heuristic; numbering, line wraps and footnotes can
  be imperfect. Check citations against the official PDF.
- Retrieval scores are uncalibrated heuristics, not proof of legal support;
  relevant wording can score low and misleading questions can score high.
  Retrieval-only mode cannot reliably recognize false premises.
- Citation formatting validation does not establish claim-level faithfulness.
  The LLM can still misinterpret passages or fail to refuse.
- This is an educational evidence-retrieval demo, not legal advice.
