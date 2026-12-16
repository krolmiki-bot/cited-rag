# Cited RAG — Polish legislation with evidence

Find the relevant legal provision for housing questions, with a source link instead of an unsupported guess.

**What it is today:** a search aid for three Polish housing acts — it shows the matching article and a link to the official text, or says it found nothing. It is not a chatbot and not legal advice; answers written by a language model are optional and not measured yet.

## The problem

Residents and property managers ask questions about housing cooperatives and owners' associations.
A general chatbot can give a confident answer without a source, and it can be wrong.
Searching through legislation by hand takes time.

## The solution

The tool first checks whether a question is about a topic it covers.
It searches the legislation and shows the most relevant excerpts, article numbers and links to official texts.
If the evidence is too weak, it refuses instead of guessing.
An optional language model writes an answer with citations to the retrieved provisions.

**What to expect:** on 32 held-out test questions the right article was among the top 5 results in **29** (Hit@5 29/32); 5 of 8 questions that should be refused were refused, and questions built on a false premise were not caught (0 of 3). Everyday wording is the weak spot: on an independent set of 30 ordinary in-scope questions, **11 were wrongly refused**. This measures search and refusal only; answers written by a language model are not measured yet. Questions and labels were written by AI, not by lawyers. (`make eval`, `make route-funnel`)

![Actual demo: Polish question, cited excerpts and official PDF links](docs/img/01-cited-demo.png)
*First question from `make demo`, with all three displayed candidates. Excerpts are evidence, not a legal answer. How to read it: "Jest podstawa" means "evidence found"; lines starting with `score=` are internal ranking values; each excerpt is the act's own text with a link to the official PDF.*

## Quickstart

**Requirements:** Make, Python 3.11 with SQLite FTS5, a CPU and internet access for the first setup. No API key or API fee is needed.

```sh
git clone https://github.com/krolmiki-bot/cited-rag.git && cd cited-rag
make quickstart
```

Run from the repository root after cloning. The first run installs dependencies, downloads the models and builds the index. It shows cited excerpts and a refusal, then runs a live routing check. The routing check measures the rules that run before retrieval. Use `make eval` for the full retrieval and refusal benchmark.

On an Apple M5 Mac with 16 GiB RAM (macOS), `time make quickstart` took 1 min 33 s from a clean clone (2026-12-12; `git clone` from GitHub included: 1 min 44 s, 2026-12-16) and about 4 s on a repeat run. The fresh download caches held about 1.1 GiB of files, including 940 MiB of models. The installed Python environment used another 921 MiB.

Optional paid generation: supply `ANTHROPIC_API_KEY` in the shell and omit `--retrieval-only` from an ask command. The question and excerpts go to Claude.
The estimated answer + judge cost is $0.74 for 34 answers and 102 judge calls (scenario, not measured; `make faithfulness-estimate`), about $0.022 per answer including judging. The default pre-call estimate limit for generation alone is $0.05, not a guaranteed billing cap.

## Who is this for

- Property managers and cooperative staff who need to locate a relevant provision quickly.
- Legal knowledge teams exploring workflows that retain the source for verification.
- Developers evaluating an evidence-first retrieval and refusal pipeline.

## What it does

Searches three bundled Polish acts and returns ranked excerpts, citations and official PDF links. The demo uses hybrid+rerank for three in-scope examples and an out-of-scope refusal; it also prints the stored test benchmark.

```sh
.venv/bin/python -m cited_rag.cli ask "Po co w ogóle istnieje spółdzielnia mieszkaniowa?" --rerank --retrieval-only
```

![Actual refusals at routing and evidence stages](docs/img/02-refusals.png)
*The Sun question is refused before retrieval; the building-fee question is wrongly refused by the evidence gate (test q06).*

## The agent layer

- **Routing:** [route.py](cited_rag/route.py) uses [topic rules](config/routing.json) to refuse selected out-of-scope questions before search or any API call (zero API cost). Measure with `make route-check`: 24/24 dev routing cases correct and 0/69 in-scope cases routed away.
- **Evidence decision:** [gate.py](cited_rag/gate.py) checks the strength of evidence and explicitly cited inactive provisions; weak evidence leads to refusal.
- **Cost control:** [config.py](cited_rag/config.py) sets `max_usd_per_answer` (default $0.05); above the estimated limit, return excerpts without calling the model.
- **Trace:** `.venv/bin/python -m cited_rag.cli trace show <id>` shows the local query record, decisions, citations, timings and cost estimate or usage when available.
- **add-act** ([skill](.agents/skills/add-act/SKILL.md)): add an official act and verify a citation using incremental indexing (`index --corpus`).
- **refresh-results** ([skill](.agents/skills/refresh-results/SKILL.md)): rerun the benchmark and reconcile README with results without tuning on test.
- **label-checker** ([agent](.claude/agents/label-checker.md)): audit expected citations against the corpus and report questionable labels without modifying the benchmark.
- These are deterministic runtime decisions, not autonomous LLM agents; the skills and reviewer support repository maintenance.
See [stage D details](docs/stage-d.md) for the incremental index, cost assumptions and routing measurements.

```mermaid
flowchart LR
    Q[Question] --> Z{Topic routing}
    Z -->|Refuse| H[Refusal]
    Z -->|Continue| D[Hybrid retrieval]
    C[(Indexed official texts)] --> D
    D --> R[Optional rerank]
    R --> G{Evidence gate}
    G -->|Insufficient or inactive| H
    G -->|Sufficient| I[Cited excerpts]
    I --> K{Estimated cost limit}
    K -->|Within limit, if enabled| J[Optional LLM + citation validation]
    K -->|Over limit or disabled| T[Local trace]
    H --> T
    J -->|Invalid citations or model refusal| H
    J -->|Cited answer| T
```

Traces are local and ignored by git; keep them private and delete when no longer needed. To regenerate these screenshots after setup, run `.venv/bin/python scripts/screenshots.py` on macOS with Chrome installed.

## How it works

- **Article/subdivision parser:** keeps legal identifiers across chunks. Excludes
  recognized inactive provisions, including those marked with footnote numbers,
  from both FTS5 and vector retrieval; retains metadata for explicit refusals.
- **Hybrid retrieval:** BM25 handles exact words; multilingual E5-small handles
  semantic matches. Reciprocal rank fusion combines ranks, not incompatible
  score scales.
- **Reranking:** a pinned multilingual
  [mMiniLM cross-encoder](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) (Apache-2.0) compares the first 20 candidates against the question, improving ranking at extra CPU cost.
  `--mode bm25|dense|hybrid` selects retrieval; `--rerank` adds the cross-encoder to hybrid.
- **Evidence gate:** explicitly named inactive provisions are refused first.
  Each mode uses its strongest raw evidence score among the first five
  candidates (hybrid checks lexical evidence and cosine similarity). Thresholds are fitted only on dev with a 10% false-refusal cap (`make calibrate`; [protocol](evals/calibration.md)).
- **Optional generation:** validates exact citation strings and refuses invalid
  output. A citation alone does not prove a claim; a separate model judge checks sentence-level support in the evaluation.

### Corpus and rights

Official ELI consolidated texts retrieved 2026-12-02:
[Housing Cooperatives Act](https://api.sejm.gov.pl/eli/acts/DU/2026/889/text/T/D20260889L.pdf),
[Cooperative Law](https://api.sejm.gov.pl/eli/acts/DU/2026/521/text/T/D20260521L.pdf),
[Ownership of Premises Act](https://api.sejm.gov.pl/eli/acts/DU/2026/232/text/T/D20260232L.pdf).
Sources, dates and hashes: [manifest](corpus/manifest.json). Normative acts are excluded from copyright by [article 4(1)](https://api.sejm.gov.pl/eli/acts/DU/2025/24/text.pdf);
MIT covers the code. Refresh with `make fetch` (curl, pdftotext) and `make index`.

## Results

![Actual independent routing and evidence funnel measurements](docs/img/03-routing-funnel.png)
*Reproduce with `make route-funnel`: two out-of-scope questions still pass, and 11 in-scope questions are wrongly refused.*

The samples are small; these are retrieval and refusal results, not legal-answer accuracy. See [confidence intervals](docs/stage-d.md#small-sample-uncertainty).

Apple Silicon laptop, CPU, Python 3.11; measured 2026-12-02.
Index: 946 fragments, 813 searchable and 133 inactive (`make index`).
Tests: 71 passed (`make test`). Test split: 32 in-scope questions and 8 expected refusals.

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

## Limits

- Routing is rule-based and tuned on a small same-author set; see [stage D](docs/stage-d.md).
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
