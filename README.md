# Cited RAG — Polish legislation with evidence

A CLI for housing cooperatives, property managers and legal knowledge teams that retrieves the exact Polish article for a question, links the official text, and refuses when its evidence gate finds insufficient support.

**Result** (held-out test, hybrid+rerank): Hit@5 **29/32**, correct refusals **5/8** (false premises **0/3**), false refusals **1/32**.  
**Status:** retrieval and refusal measured; answer faithfulness with a live model not measured yet (needs an API key). On an independent set of everyday-language questions it over-refuses: 11/30 in-scope questions refused (`make route-funnel`, see Limits).

These come from small samples (n=32, n=8, n=3): a signal, not proof. The approximate 95% Wilson interval for Hit@5 is
75.8%–96.8%; for refusals 5/8 it is 30.6%–86.3%, for false premises 0/3 it is 0.0%–56.2%. Reproduce with
`make eval` (counts) and this one-liner (intervals):
```sh
python3 -c "from math import sqrt;z=1.96
for k,n in((29,32),(5,8),(0,3)):p=k/n;d=1+z*z/n;c=p+z*z/(2*n);m=z*sqrt(p*(1-p)/n+z*z/(4*n*n));print(f'{k}/{n}: {(c-m)/d:.1%} to {(c+m)/d:.1%}')"
```
These are retrieval results, not legal-answer accuracy.

```mermaid
flowchart LR
    A[Bundled ELI texts] --> B[Article parser]
    B --> C[(SQLite FTS5 + embeddings)]
    Q[Question] --> Z{Topic routing}
    Z -->|Out of scope| H
    Z -->|In scope| D[BM25 + cosine]
    C --> D
    D --> F[Rank fusion]
    F --> R[Optional rerank]
    R --> G{Evidence + inactive provision check}
    G -->|Insufficient| H[Refusal]
    G -->|Sufficient| I[Cited excerpts]
    I --> K{Cost limit}
    K -->|Over max_usd_per_answer| T
    K -->|Within limit| J[Optional LLM + citation validation]
    H --> T[Local trace]
    I --> T
    J --> T
```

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
.venv/bin/python -m cited_rag.cli ask "Kiedy i w jakiej formie zarząd zawiadamia każdego właściciela lokalu o terminie zebrania?" --rerank --retrieval-only
```

Actual output of `make demo` (first candidate of each question shown; the other
candidates and the trace line are omitted):
```text
Q: Po co w ogóle istnieje spółdzielnia mieszkaniowa?
Jest podstawa (kandydaci powyżej progu; nie jest to odpowiedź prawna).
  [Ustawa o spółdzielniach mieszkaniowych, art. 1, ust. 1] https://api.sejm.gov.pl/eli/acts/DU/2026/889/text/T/D20260889L.pdf
  Celem spółdzielni mieszkaniowej, zwanej dalej „spółdzielnią”, jest zaspokajanie potrzeb mieszkaniowych i innych potrzeb członków oraz ich rodzin, przez dostarczanie członkom samodzielnych lokali mieszkalnych lub domów je…
  score=0.0164; bm25=None; cosine=0.892625093460083

Q: Kiedy i w jakiej formie zarząd zawiadamia każdego właściciela lokalu o terminie zebrania?
Jest podstawa (kandydaci powyżej progu; nie jest to odpowiedź prawna).
  [Ustawa o własności lokali, art. 32, ust. 1] https://api.sejm.gov.pl/eli/acts/DU/2026/232/text/T/D20260232L.pdf
  O zebraniu ogółu właścicieli lokali zarząd lub zarządca, któremu zarząd nieruchomością wspólną powierzono w sposób określony w art. 18 ust. 1, zawiadamia każdego właściciela lokalu na piśmie przynajmniej na tydzień przed…
  score=0.0328; bm25=21.86891091897666; cosine=0.9219822883605957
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

## Three patterns for safety and cost (stage D)

Written from scratch for this repo; all three run offline and none changes the
retrieval metrics above (`make eval` gives the same Hit@5, MRR@10 and refusal counts).

- **Routing before retrieval.** Questions on topics the system does not cover
  (tax, criminal law, advice in a specific court case, medicine, labour law, ...)
  are refused with a stated reason before any search and before any model call.
  Rules live in [`config/routing.json`](config/routing.json): a topic rule fires
  only if the question names none of the covered subjects (cooperatives, premises,
  property), so words like "podatek" or "pozew" inside an in-scope question do not
  route it away. The demo shows the line `routed: refused before retrieval`.
  Measure with `make route-check`:
  ```text
  routing dev: 24/24 correct
  in-scope questions routed away: 0/69
  ```
  The 24 dev questions are in [`evals/routing.jsonl`](evals/routing.jsonl); the 69 are every
  non-out-of-scope question in `evals/cases.jsonl` (dev and test). Limits: the
  routing set and the rules were written by the same author, there is no held-out
  routing test split, and the 24/24 is a fit to dev, not a generalisation estimate.
  A separate frozen routing set ([`evals/routing_independent.jsonl`](evals/routing_independent.jsonl),
  60 questions, written by a separate AI agent that saw neither the routing rules
  nor the other question sets; SHA-256 committed in `evals/routing_independent.sha256`
  before the single measurement) gives:
  ```text
  routing independent out_of_scope refused before retrieval: 7/30
  routing independent in_scope wrongly refused: 0/30
  ```
  Routing is a deliberately conservative first filter: it wrongly refused 0 of 30
  in-scope questions and stopped 7 of 30 out-of-scope ones before retrieval; the
  other 23 go on to the evidence gate. Small sample: Wilson 95% intervals are
  11.8%–40.9% (7/30) and 0.0%–11.4% (0/30), same one-liner as above with `(7,30),(0,30)`.
  The rules were not changed after this measurement. Per-question ids: `results/routing_independent.json`.
  Whole funnel (routing, then hybrid+rerank retrieval and the evidence gate, no model call;
  `make route-funnel`, ids in `results/routing_funnel.json`): 28/30 out-of-scope questions
  are refused by routing or the evidence gate, and 11/30 in-scope questions are refused
  by one of them. Those 11 are wrong refusals by the set's labels (written by a model,
  not checked by a lawyer); they are everyday questions such as "Czy zarządca bloku może
  sam zdecydować o remoncie dachu…" (the set's `kind` field marks 5 of the 11 as
  colloquial, typo or keyword-free wording). Wilson 95% intervals: 78.7%–98.2% (28/30)
  and 21.9%–54.5% (11/30). The gate was not changed after this measurement.
  Routing is deliberately conservative: it misses out-of-scope questions that
  mention a covered subject (for example tax on a premises), which the evidence
  gate then handles. 14 of 17 out-of-scope questions in `evals/cases.jsonl` are
  routed (informational, not used for tuning).
- **Cost limit per answer.** Before a model call the code estimates its cost offline
  (`cited_rag/estimate.py`, no network) and compares it with `max_usd_per_answer`
  (`cited_rag/config.py`, default 0.05 USD, override with the `MAX_USD_PER_ANSWER`
  environment variable). Above the limit the answer is the cited provisions only,
  with a note, and the model is not called. The estimate and the limit are in the
  trace next to the actual cost. The estimate is a scenario (three sentences
  citing every excerpt), not a tokenizer measurement. Not tested against a real API
  response, because stage D makes no paid calls.
- **Adding an act without a full re-embed.** Only new or changed fragments are
  embedded; unchanged ones keep their stored vectors, and an act removed from the
  manifest leaves the index:
  ```sh
  .venv/bin/python -m cited_rag.cli index --corpus corpus --db .cache/index.sqlite
  # index: embedded 0 fragments, reused 813 fragments
  ```
  A different embedding model or index schema re-embeds everything. `make index`
  still rebuilds the whole index.

## Results

Apple Silicon laptop, CPU, Python 3.11; measured 2026-12-02.
Index: 946 fragments, 813 searchable and 133 inactive (`make index`).
Tests: 70 passed (`make test`). Test split: 32 in-scope questions and 8 expected refusals.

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

`make eval` reproduces both tables (about 25 s on this laptop, under a minute on a slower desktop CPU); rankings and decisions
repeat across runs. Full [dev and per-kind results](results/ablation.md),
[failures](results/failures.md) and [methodology](evals/README.md).
Hybrid+rerank improved ranking, but none of the modes refused false premises.

**Why refusals differ between dev and test.** On dev, hybrid+rerank refuses correctly
18/20 (out of scope 14/15, repealed 4/4, false premise 0/1); on test it is 5/8
(out of scope 2/2, repealed 3/3, false premises 0/3). Both come from the
"Correct refusals" rows of `results/ablation.md`, produced by `make eval`. The
thresholds were fitted on dev (`make calibrate`), so dev is a fit, not validation.
The two splits also hold different kinds of refusal: dev is 15 of 20 out-of-scope
questions, test is 3 of 8 false premises. A false premise needs the system to
understand that the question contradicts the law, which a gate based on matching
scores does not do: the cited provision is on topic, so the score passes.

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

- Routing is rule-based and tuned on a small same-author set; see stage D above.
  It is a narrow, word-based first filter (7/30 out-of-scope refused, 0/30 in-scope
  wrongly refused on the independent set, `make route-check`); the evidence gate is
  the second line. An earlier manual spot check (not reproducible) also found one
  in-scope question routed away ("Czy urlop zarządcy bloku…" went to labour law);
  the rules were not changed to fit it.
- Everyday questions are the main weakness: on the independent set the evidence gate
  refused 11 of 30 in-scope questions (`make route-funnel`), against 1 of 32 on the
  held-out test. Thresholds were fitted on dev questions written by the same model
  as the test; the independent set was written separately. The cause is not measured.
- Refusal rates differ between dev and test (18/20 vs 5/8) because thresholds are
  fitted on dev and the kinds of refusal differ; false premises are the weak spot
  (0/3 on test); see Results.
- Snapshot only: amendments, other acts, local statutes and case law are absent.
- PDF parsing is heuristic; verify the cited text against the official PDF.
  Known display artifact: a footnote number from the PDF can trail the marker of a
  repealed provision, for example `(utracił moc)16)` for art. 44 ust. 1 of the
  Housing Cooperatives Act.[^art44] It only affects the displayed text:
  the refusal is still issued, and repealed refusals count 3/3 on test and 4/4
  on dev in `make eval`. Whether other repealed fragments show similar trailing text: not checked.
- False premises can pass the gate (q50, q56, q59); generation is unmeasured.
- Missing evidence: oral resignation (q26), minimum board size (q29);
  a building fee shortfall (q06) was falsely refused.
- Small, model-authored benchmark; the model judge is not a legal expert.
- Before client use: expert validation, current documents, privacy and access
  controls, retention policy, monitoring and a user interface. Not legal advice.

## Who did what

- **The owner (a person):** chose the task and the legal domain, wrote the
  acceptance criteria and limits, accepted each build stage.
- **AI agents (coding agents):** wrote the code, tests, the question set and
  labels, and the documentation; separate agent reviews checked each stage; a
  label-checking agent reviewed the labels ([label review](results/label-review.md));
  another agent, without access to the rules, wrote the independent routing set.
- **Checked by:** unit tests, stage gates, the frozen test-set hash and
  reproducible results. No person reviewed the code line by line; the question
  set and labels were written by a model (see Limits).

[^art44]: Reproduce: `.venv/bin/python -m cited_rag.cli ask "Co mówi art. 44 ust. 1 ustawy o spółdzielniach mieszkaniowych?" --rerank --retrieval-only`
