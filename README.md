# Cited RAG — Polish legislation with evidence

For housing cooperatives, property managers and legal knowledge teams, finding
the right provision matters more than receiving a plausible answer. This CLI
retrieves the exact Polish article or subdivision, links to the official text,
and refuses when its evidence gate finds insufficient support.

```mermaid
flowchart LR
    A[Bundled ELI texts] --> B[Article parser]
    B --> C[(SQLite FTS5 + embeddings)]
    Q[Question] --> D[BM25 + cosine]
    C --> D
    D --> F[Rank fusion]
    F --> R[Optional rerank]
    R --> G{Evidence + inactive provision check}
    G -->|Insufficient| H[Refusal]
    G -->|Sufficient| I[Cited excerpts]
    I --> J[Optional LLM + citation validation]
    H --> T[Local trace]
    I --> T
    J --> T
```

**Measured on the held-out test split, hybrid+rerank:** Hit@5 **29/32 (90.62%)**,
correct refusals **5/8** (false premises **0/3**), false refusals **1/32**.
Reproduce with `make eval`. These are retrieval results, not legal-answer accuracy.

## Quickstart

Python 3.11, SQLite with FTS5, CPU laptop. First setup needs internet to install
dependencies and download two public models (about 2 min on the review laptop;
run `time make setup` to measure yours). Thereafter the demo and benchmark run
offline with no API fee.

```sh
make setup
make demo
make eval
```

## What it does

Searches three bundled Polish acts and returns ranked excerpts, citations and
official PDF links. The demo uses hybrid+rerank and prints the held-out benchmark
after three in-scope examples and an out-of-scope refusal.

```sh
.venv/bin/python -m cited_rag.cli ask "Po co w ogóle istnieje spółdzielnia mieszkaniowa?" --rerank --retrieval-only
.venv/bin/python -m cited_rag.cli ask "Co mówi art. 44 ust. 1 ustawy o spółdzielniach mieszkaniowych?" --rerank --retrieval-only
```

Actual output excerpts (other candidates omitted):
```text
Q: Po co w ogóle istnieje spółdzielnia mieszkaniowa?
Jest podstawa (kandydaci powyżej progu; nie jest to odpowiedź prawna).
  [Ustawa o spółdzielniach mieszkaniowych, art. 1, ust. 1] https://api.sejm.gov.pl/eli/acts/DU/2026/889/text/T/D20260889L.pdf

Q: Co mówi art. 44 ust. 1 ustawy o spółdzielniach mieszkaniowych?
Brak podstawy w dostarczonych przepisach. Przepis uchylony lub pominięty: [Ustawa o spółdzielniach mieszkaniowych, art. 44, ust. 1] (https://api.sejm.gov.pl/eli/acts/DU/2026/889/text/T/D20260889L.pdf) (utracił moc)16)
```

Optional paid generation: supply `ANTHROPIC_API_KEY` in the shell and omit
`--retrieval-only`. The question and excerpts go to Claude; claims must cite
the supplied provisions. The demo always disables the key.
Inspect the local query trace with the ID printed by the CLI:

```sh
.venv/bin/python -m cited_rag.cli trace show <id>
```

Traces record ranked citations, source links, scores, decisions, timings and
estimated API cost from reported tokens. `traces/queries.jsonl` is ignored by git;
questions may contain sensitive information. Keep traces private and delete
them when no longer needed.

## How it works

- **Article/subdivision parser:** keeps legal identifiers across chunks. Excludes
  recognized inactive provisions, including those marked with footnote numbers,
  from both FTS5 and vector retrieval; retains metadata for explicit refusals.
- **Hybrid retrieval:** BM25 handles exact words; multilingual E5-small handles
  semantic matches. Reciprocal rank fusion combines ranks, not incompatible
  score scales.
- **Reranking:** a pinned multilingual
  [mMiniLM cross-encoder](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1)
  (Apache-2.0) compares the first 20 candidates against the question, improving
  ranking at extra CPU cost. `--mode bm25|dense|hybrid` selects retrieval;
  `--rerank` adds the cross-encoder to hybrid.
- **Evidence gate:** explicitly named inactive provisions are refused first.
  Each mode uses its strongest raw evidence score among the first five
  candidates (hybrid checks lexical evidence and cosine similarity).
  Thresholds are fitted only on dev with a 10% false-refusal cap.
  Reproduce with `make calibrate`; see [protocol](evals/calibration.md).
- **Optional generation:** validates exact citation strings and refuses invalid
  output. A citation alone does not prove a claim, so a separate model judge
  checks sentence-level support in the evaluation.

### Corpus and rights

Official ELI consolidated texts retrieved 2026-12-02:
[Housing Cooperatives Act](https://api.sejm.gov.pl/eli/acts/DU/2026/889/text/T/D20260889L.pdf),
[Cooperative Law](https://api.sejm.gov.pl/eli/acts/DU/2026/521/text/T/D20260521L.pdf),
[Ownership of Premises Act](https://api.sejm.gov.pl/eli/acts/DU/2026/232/text/T/D20260232L.pdf).
Sources, dates and hashes: [manifest](corpus/manifest.json). Normative acts are excluded from copyright by [article 4(1)](https://api.sejm.gov.pl/eli/acts/DU/2025/24/text.pdf);
MIT covers the code. Refresh with `make fetch` (curl, pdftotext) and `make index`.

## Results

Apple Silicon laptop, CPU, Python 3.11; measured 2026-12-02.
Index: 946 fragments, 813 searchable and 133 inactive (`make index`).
Tests: 39 passed (`make test`). Test split: 32 in-scope questions and 8 expected refusals.

| Variant | Hit@5 | MRR@10 |
|---|---:|---:|
| bm25 | 78.12% | 0.6047 |
| dense | 78.12% | 0.7540 |
| hybrid | 87.50% | 0.7682 |
| hybrid+rerank | 90.62% | 0.8516 |

| Variant | Correct refusals | False refusals |
|---|---:|---:|
| bm25 | 5/8 | 2/32 |
| dense | 5/8 | 3/32 |
| hybrid | 5/8 | 4/32 |
| hybrid+rerank | 5/8 | 1/32 |

`make eval` reproduces both tables (about 25 s on this laptop); rankings and decisions
repeat across runs. Full [dev and per-kind results](results/ablation.md),
[failures](results/failures.md) and [methodology](evals/README.md).
Hybrid+rerank improved ranking, but none of the modes refused false premises.

- Faithfulness: **not yet measured** — `make faithfulness` (requires API key).
- Estimated answer + judge cost: **$0.74 USD** per test run (Claude Sonnet 4.6,
  scenario, not measurement); reproduce offline with `make faithfulness-estimate`.
  [Assumptions and judge validation](evals/faithfulness.md).

## Working with agents

- **add-act:** In Claude Code, use `/add-act DU/1964/93`; in Codex, ask to use the add-act skill with the ELI address.
- **refresh-results:** In Claude Code, use `/refresh-results`; in Codex, ask to use the refresh-results skill.
- **label-checker:** In Claude Code, ask for the label-checker agent; in Codex, ask to follow its instructions in `.claude/agents/label-checker.md`.

See [architecture](docs/architecture.md) and [design decisions](docs/decisions.md).

## Limits

- Snapshot only: amendments, other acts, local statutes and case law are absent.
- PDF parsing is heuristic; verify the cited text against the official PDF.
- False premises can pass the gate (q50, q56, q59); generation is unmeasured.
- Missing evidence: oral resignation (q26), minimum board size (q29);
  a building fee shortfall (q06) was falsely refused.
- Small, model-authored benchmark; the model judge is not a legal expert.
- Before client use: expert validation, current documents, privacy and access
  controls, retention policy, monitoring and a user interface. Not legal advice.

Built with coding agents, with explicit retrieval and calibration decisions,
offline regression tests, measured ablations and independent review feedback.
