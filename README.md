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
    F --> R[Optional cross-encoder rerank]
    R --> G{Evidence threshold}
    G -->|Below threshold| H[Refusal]
    G -->|Above threshold| I[Cited excerpts]
    I --> J[Optional LLM]
```

Measured test split: **90.62% Hit@5**, **0.8516 MRR@10**,
**12.50% correct refusals** for hybrid+rerank. Reproduce with `make eval`.

## Quickstart

Requires Python 3.11, SQLite with FTS5, and a CPU laptop. The first run
downloads the public multilingual E5-small and mMiniLM cross-encoder models
into a repository-local cache; the legal text is bundled.
No legal-corpus download or API key is required for the demo.

```sh
make setup
make demo
make eval
```

Setup needs an internet connection; demo and evaluation then run offline.
The demo and evaluation cost no API fees. Warm setup took 5.66 s locally
(`time make setup`); a fresh setup also downloads both models and depends on
network speed.

Ask a question (after setup):

```sh
.venv/bin/python -m cited_rag.cli ask "Co powinien określać statut spółdzielni?" --mode hybrid
.venv/bin/python -m cited_rag.cli ask "Co powinien określać statut spółdzielni?" --rerank --retrieval-only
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
`--mode bm25|dense|hybrid` exposes each retrieval path. For hybrid retrieval, `--rerank` rescores the first 20 RRF candidates
with the multilingual [mMiniLM cross-encoder](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1)
(Apache-2.0, pinned revision in `cited_rag/config.py`). The cross-encoder
compares each question–passage pair directly, at higher CPU cost. Set `EMBED_MODEL` to change the
embedding model (choose an E5-compatible encoder); a changed model or corpus
triggers reindexing. The default model revision is pinned; model weights are
not committed. After setup, cached weights support offline operation.

The refusal threshold uses raw BM25 or cosine scores, not RRF scores (which
only reflect rank). The default Stage A thresholds (BM25 2.0, cosine 0.82)
are unchanged; reranking preserves the raw scores. Optional generation requests atomic claims with exact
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

Measured on an Apple Silicon laptop (CPU, Python 3.11), 2026-12-02:
 
| Check | Observed | Reproduce |
|---|---:|---|
| Parsed fragments (searchable) | 946 (823) | `make index` |
| Index build, cached model | 8.39 s | `make index` |
| Demo with warm index and model | 2.63 s | `time make demo` |
| Demo evidence decisions | 3 candidates found, 1 refusal | `make demo` |
| Offline unit/integration tests | 14 passed | `make test` |

Timings vary with hardware and cache state. The demo queries are illustrative,
not an accuracy benchmark.

**Test split ablation** (32 in-scope + 8 expected-refusal questions):

| Variant | Hit@5 | MRR@10 | Questions (in scope / total) | s/question |
|---|---:|---:|---:|---:|
| bm25 | 78.12% | 0.6047 | 32 / 40 | 0.000 |
| dense | 78.12% | 0.7540 | 32 / 40 | 0.011 |
| hybrid | 87.50% | 0.7682 | 32 / 40 | 0.009 |
| hybrid+rerank | 90.62% | 0.8516 | 32 / 40 | 0.298 |

| Variant | Correct refusals (out of scope / false premise / repealed) | False refusals (in scope) |
|---|---:|---:|
| bm25 | 0.00% (8 cases) | 0.00% (32 cases) |
| dense | 25.00% (8 cases) | 0.00% (32 cases) |
| hybrid | 0.00% (8 cases) | 0.00% (32 cases) |
| hybrid+rerank | 12.50% (8 cases) | 0.00% (32 cases) |

Reproduce: `make eval` (16.33 s wall time, including model loading, with a warm
index; individual query times are rounded). Hit@5 and MRR@10 measure retrieval;
the refusal table measures the unchanged retrieval-only gate on its first five
fragments. All non-time metrics and rankings repeated on two runs.

On this small set, fusion improves Hit@5, reranking improves both Hit@5 and
ranking quality at additional CPU cost, but the refusal gate remains unreliable
(only one of eight expected refusals in the strongest retrieval variant).
See [all failures](results/failures.md) and [evaluation methodology](evals/README.md).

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
- The evaluation is small (60 model-authored questions, 40 in the test split),
  based on the bundled legislation rather than an independent expert benchmark.
  A valid citation can be context-dependent; unlisted valid sources can score as misses.
  Before deployment, validate labels and routing with domain experts.
- Observed failures with hybrid+rerank: an oral resignation from membership
  retrieves exclusion provisions instead of Cooperative Law art. 22 (q26);
  a question on the minimum supervisory-board size misses art. 45 § 1 (q29);
  a question asking for current duties under repealed Housing Act art. 17
  is incorrectly accepted (q51). These are candidate decisions, not generated
  legal answers.
- This is an educational evidence-retrieval demo, not legal advice.

Built with coding agents; checked with offline unit tests and measured retrieval
ablations. Independent review is a separate release gate.
