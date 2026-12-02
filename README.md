# Cited RAG — Polish legislation with evidence

A small CLI that searches official Polish legislation and returns the exact
article and subdivision behind each candidate answer. No paid API key needed
to build the index or inspect retrieval.

## What it does

- Searches three bundled consolidated acts, using lexical and semantic retrieval.
- Returns excerpts with article, paragraph or section identifiers; excludes repealed provisions.
- Refuses on explicit inactive provisions or insufficient relevance scores.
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
    R --> P{Explicit inactive provision check}
    Q --> P
    C --> P
    P -->|Inactive| X[Refusal with citation]
    P -->|Otherwise| G{Mode-specific evidence gate}
    G -->|Below threshold| H[Refusal]
    G -->|Above threshold| I[Cited excerpts]
    I --> J[Optional LLM with citation guard]
    J --> T[Local JSONL trace]
    I --> T
    X --> T
    H --> T
```

Measured test split: **90.62% Hit@5**, **0.8516 MRR@10**,
**62.50% correct refusals** for hybrid+rerank. Reproduce with `make eval`.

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
the question and retrieved excerpts. The configured model is Claude Sonnet 4.6; changing the model also requires a configured price.
Do not put secrets in version control.

Each question prints a trace ID. Inspect it without loading a model:

```sh
.venv/bin/python -m cited_rag.cli trace show <id>
```

The local ignored `traces/queries.jsonl` records the question, ordered candidates,
raw and combined scores, gate/model decision, retrieval and answer timings,
token counts and estimated USD cost. Retrieval-only requests cost no API fees.
Questions may be sensitive: keep traces private and remove them when no longer
needed. No credentials or raw API response are saved.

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

The gate checks an explicitly named act and article (or subdivision) against
inactive entries in the index; confirmed repealed or omitted provisions return
a refusal with the inactive citation. It recognizes adjacent article/act references
in the bundled acts, not arbitrary legal citations. Otherwise, each variant uses
the maximum evidence scores among its first five candidates:

| Variant | Accept only if |
|---|---|
| bm25 | BM25 ≥ 5.767170 |
| dense | Cosine ≥ 0.852289 |
| hybrid | A BM25 score exists (≥ -1e9) AND cosine ≥ 0.850739 |
| hybrid+rerank | Cross-encoder score ≥ -1.066176 |

These fixed thresholds in `cited_rag/config.py` maximize correct refusals
on dev under a ≤10% false-refusal constraint, with ties broken as described
in the [calibration protocol](evals/calibration.md). Reproduce selection with
`make calibrate`; the frozen test split is not used for calibration. Optional generation requests atomic claims with exact
citations and rejects malformed or unknown citation strings. This does not
prove that a claim is entailed by a cited passage. The evaluation splits each
claim into sentences and asks a separate model call to assess each sentence
against only its cited excerpts, using a boolean JSON schema. Invalid judge
output aborts the run rather than being counted as a verdict.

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
| Demo with warm index and model | 2.69 s | `time make demo` |
| Demo evidence decisions | 3 candidates found, 1 refusal | `make demo` |
| Offline unit/integration tests | 31 passed | `make test` |

Timings vary with hardware and cache state; 0.000 s indicates sub-millisecond rounding. The demo queries are illustrative,
not an accuracy benchmark.

**Test split ablation** (32 in-scope + 8 expected-refusal questions):

| Variant | Hit@5 | MRR@10 | Questions (in scope / total) | s/question |
|---|---:|---:|---:|---:|
| bm25 | 78.12% | 0.6047 | 32 / 40 | 0.000 |
| dense | 78.12% | 0.7540 | 32 / 40 | 0.006 |
| hybrid | 87.50% | 0.7682 | 32 / 40 | 0.006 |
| hybrid+rerank | 90.62% | 0.8516 | 32 / 40 | 0.242 |

| Split | Variant | Correct refusals before → after | False refusals before → after |
|---|---|---:|---:|
| test | bm25 | 0/8 → 5/8 | 0/32 → 2/32 |
| test | bm25: out_of_scope | 0/2 → 2/2 | — |
| test | bm25: repealed | 0/3 → 3/3 | — |
| test | bm25: false_premise | 0/3 → 0/3 | — |
| test | dense | 2/8 → 5/8 | 0/32 → 3/32 |
| test | dense: out_of_scope | 2/2 → 2/2 | — |
| test | dense: repealed | 0/3 → 3/3 | — |
| test | dense: false_premise | 0/3 → 0/3 | — |
| test | hybrid | 0/8 → 5/8 | 0/32 → 4/32 |
| test | hybrid: out_of_scope | 0/2 → 2/2 | — |
| test | hybrid: repealed | 0/3 → 3/3 | — |
| test | hybrid: false_premise | 0/3 → 0/3 | — |
| test | hybrid+rerank | 1/8 → 5/8 | 0/32 → 1/32 |
| test | hybrid+rerank: out_of_scope | 1/2 → 2/2 | — |
| test | hybrid+rerank: repealed | 0/3 → 3/3 | — |
| test | hybrid+rerank: false_premise | 0/3 → 0/3 | — |
| dev | bm25 | 1/20 → 9/20 | 0/26 → 0/26 |
| dev | bm25: out_of_scope | 1/15 → 5/15 | — |
| dev | bm25: repealed | 0/4 → 4/4 | — |
| dev | bm25: false_premise | 0/1 → 0/1 | — |
| dev | dense | 8/20 → 19/20 | 0/26 → 1/26 |
| dev | dense: out_of_scope | 8/15 → 15/15 | — |
| dev | dense: repealed | 0/4 → 4/4 | — |
| dev | dense: false_premise | 0/1 → 0/1 | — |
| dev | hybrid | 1/20 → 19/20 | 0/26 → 1/26 |
| dev | hybrid: out_of_scope | 1/15 → 15/15 | — |
| dev | hybrid: repealed | 0/4 → 4/4 | — |
| dev | hybrid: false_premise | 0/1 → 0/1 | — |
| dev | hybrid+rerank | 4/20 → 18/20 | 0/26 → 1/26 |
| dev | hybrid+rerank: out_of_scope | 4/15 → 14/15 | — |
| dev | hybrid+rerank: repealed | 0/4 → 4/4 | — |
| dev | hybrid+rerank: false_premise | 0/1 → 0/1 | — |

Dev was used for calibration, not independent validation. Before = Stage A gate.
Elapsed: 24.77 s (both splits, includes loading and index check/build).

Reproduce both tables with `make eval`; Hit@5 and MRR@10 measure retrieval
before the gate, which did not change ranking. Non-time scores, rankings and
decisions repeated on two runs.

On this small test set, hybrid+rerank improves refusal from 1/8 to 5/8
(including every out-of-scope and inactive case), at the cost of one false
refusal, but none of the three false-premise cases is refused.
See [all failures](results/failures.md) and [evaluation methodology](evals/README.md).

### Generation and faithfulness

**Not yet measured** (2026-12-02; configured answer and judge model: Claude
Sonnet 4.6; actual run cost not yet measured). Reproduce with:

```sh
make faithfulness
make judge-check
```

Both commands require an explicitly supplied API key; without one they exit
successfully with a clear not-measured message and make no API calls.
The first evaluates the frozen test split using hybrid+rerank, records sentence
coverage among generated claims, correct refusals (including false premises
separately), false refusals and combined answer/judge cost in
`results/faithfulness.json`. Malformed model outputs are tracked separately
and are not counted as correct refusals. The second compares the model judge
against ten manually assigned contrast labels in
[`evals/judge_check.md`](evals/judge_check.md). Neither is a human expert review.

The standard uncached USD token rates are configured in `cited_rag/config.py`
from the [official pricing table](https://platform.claude.com/docs/en/about-claude/pricing)
(checked 2026-12-02). Estimated run cost is the sum of input and output token
charges from all answer and judge calls; actual cost depends on generated
sentences and token usage. No paid run was made in this build, so there is no
empirical run-cost estimate. Review pricing before opting in.

## Limits

- A snapshot is not necessarily today's law: amendments after consolidation,
  transitional provisions outside the annex and other acts are not included.
- PDF layout extraction is heuristic; numbering, line wraps and footnotes can
  be imperfect. Check citations against the official PDF.
- Retrieval scores are uncalibrated heuristics, not proof of legal support;
  relevant wording can score low and misleading questions can score high.
  Retrieval-only mode failed every false-premise test question; checking
  refusal with a generation model is implemented but not yet measured. BM25 still accepts
  10 of 15 out-of-scope dev questions; even hybrid+rerank accepts one.
  Hybrid without reranking falsely refuses 4/32 in-scope test cases.
- Citation formatting validation does not establish claim-level faithfulness.
  The LLM can still misinterpret passages or fail to refuse. A model judge can share
  the generator’s biases; sentence coverage does not measure completeness or overall
  legal correctness. Sentence splitting is heuristic.
- The evaluation is small (86 model-authored questions, 40 unchanged test and 46 calibration dev),
  based on the bundled legislation rather than an independent expert benchmark.
  A valid citation can be context-dependent; unlisted valid sources can score as misses.
  Before deployment, validate labels and routing with domain experts.
- Observed failures with hybrid+rerank: an oral resignation from membership
  retrieves exclusion provisions instead of Cooperative Law art. 22 (q26);
  a question on the minimum supervisory-board size misses art. 45 § 1 (q29);
  a question on a building fee shortfall is falsely refused (q06);
  a false premise about exclusive roof use is accepted (q50). These are candidate decisions, not generated
  legal answers.
- This is an educational evidence-retrieval demo, not legal advice.

Built with coding agents; checked with offline unit tests and measured retrieval
ablations. Independent review is a separate release gate.
