# Cited RAG — Polish legislation with evidence

For property managers, housing cooperatives and owners' associations that need to find a relevant provision in Polish housing legislation.

The tool searches three Polish housing acts and returns cited excerpts with links to official texts. It does not provide legal advice. Optional generated answers have yet to be evaluated.

**Po polsku.** Zadajesz pytanie o przepisy z trzech ustaw mieszkaniowych. Dostajesz do trzech fragmentów z linkiem do urzędowego tekstu albo odmowę. To nie jest porada prawna. Właściwy przepis nie zawsze jest pierwszy, a program czasem odmawia, choć odpowiedź jest w ustawie.

Built by AI coding agents to one person's acceptance criteria ([who did what](#who-did-what)) · [Case study, EN/PL](docs/case-study.md)

## The problem

Checking a housing question by hand means finding the provision and opening the official text to verify it.

**For 29 of 32 held-out housing questions, the right provision was among the first five results** (Hit@5, `make eval`; the demo and `make ask` display the first three). On a separate set of 30 everyday questions, the tool refused 11 that the acts do answer (`make route-funnel`). It refuses when it finds too little evidence. After setup, `make demo` shows both cited excerpts and a refusal.

![Actual demo: Polish question, cited excerpts and official PDF links](docs/img/01-cited-demo.png)
*First question from `make demo` with all three displayed candidates. The question asks why a housing cooperative exists. “Jest podstawa” means “evidence found”. Read the article, the excerpt and the link; the `score=` and `rerank=` lines are technical diagnostics (`rerank=` sets the order).*

## Quickstart

**Requirements:** Make, Python 3.11 with SQLite FTS5, a CPU and internet access for the first setup. No API key or API fee is needed.

```sh
git clone https://github.com/krolmiki-bot/cited-rag.git && cd cited-rag
make quickstart
```

Run from the repository root after cloning. During setup, the line `No sentence-transformers model found … Creating a new one with mean pooling` is expected. The first run installs dependencies, downloads the models and builds the index. It shows cited excerpts and a refusal, then runs a live routing check. The routing check measures the rules that run before retrieval. Use `make eval` for the full retrieval and refusal benchmark.

On an Apple M5 Mac with 16 GiB RAM (macOS), `time make quickstart` took 1 min 33 s from a clean clone (2026-12-12; `git clone` from GitHub included: 1 min 44 s, 2026-12-16) and about 4 s on a repeat run. Another clean clone on 2026-12-23 took 2 min 3 s. The fresh download caches held about 1.1 GiB of files, including 940 MiB of models. The installed Python environment used another 921 MiB.

For optional paid generation, run `.venv/bin/python -m cited_rag.cli ask "<question>" --rerank` with `ANTHROPIC_API_KEY` in the shell. `make ask` only retrieves excerpts.
The estimated answer + judge cost is $0.74 for 34 answers and 102 judge calls (scenario, not measured; `make faithfulness-estimate`), about $0.022 per answer including judging. The default pre-call estimate limit for generation alone is $0.05, not a guaranteed billing cap.

## What it does

The demo uses hybrid search with reranking for three in-scope examples and an out-of-scope refusal. It also prints the stored test benchmark.

![Actual refusals at routing and evidence stages](docs/img/02-refusals.png)
*The Sun question is refused before retrieval; the building-fee question is wrongly refused by the evidence gate (test q06).*

## Ask your own question

```sh
make ask Q="Czy wspólnota może pobierać zaliczki na koszty zarządu?"
```

The first run downloads about 940 MiB of models during setup. `make ask` uses the demo's routing, search and refusal pipeline. See Security for offline use and traces.

The answer is a list of up to three candidate articles, and the right one is not always first: for the example above, art. 15 ust. 1 of the Act on the Ownership of Premises (advance payments for management costs) comes third. On an independent set of 30 everyday questions, 11 were refused even though the answer is in the acts (`make route-funnel`).

## Guardrails: when it refuses, what it costs, what it logs

These are fixed rules in code, not autonomous LLM agents; the skills and the reviewer support repository maintenance.

- **Routing:** [route.py](cited_rag/route.py) uses [topic rules](config/routing.json) to refuse selected out-of-scope questions before search or any API call (zero API cost). Measure with `make route-check`: 24/24 dev routing cases correct and 0/69 in-scope cases routed away.
- **Evidence decision:** [gate.py](cited_rag/gate.py) checks the strength of evidence and explicitly cited inactive provisions; weak evidence leads to refusal.
- **Cost control:** [config.py](cited_rag/config.py) sets `max_usd_per_answer` (default $0.05); above the estimated limit, return excerpts without calling the model.
- **Trace:** `.venv/bin/python -m cited_rag.cli trace show <id>` shows the local query record, decisions, citations, timings and cost estimate or usage when available.
- **add-act** ([skill](.agents/skills/add-act/SKILL.md)): add an official act and verify a citation using incremental indexing (`index --corpus`).
- **refresh-results** ([skill](.agents/skills/refresh-results/SKILL.md)): rerun the benchmark and reconcile README with results without tuning on test.
- **label-checker** ([agent](.claude/agents/label-checker.md)): audit expected citations against the corpus and report questionable labels without modifying the benchmark.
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

To regenerate these screenshots after setup, run `.venv/bin/python scripts/screenshots.py` on macOS with Chrome installed.

## How it works

- **Article/subdivision parser:** keeps legal identifiers across chunks. It excludes recognized inactive provisions, including those marked with footnote numbers, from both FTS5 and vector retrieval and keeps metadata for explicit refusals.
- **Hybrid retrieval:** BM25 handles exact words and multilingual E5-small handles semantic matches. Reciprocal rank fusion combines ranks, not the two incompatible score scales.
- **Reranking:** a pinned multilingual
  [mMiniLM cross-encoder](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) (Apache-2.0) compares the first 20 candidates against the question, improving ranking at extra CPU cost.
  `--mode bm25|dense|hybrid` selects retrieval; `--rerank` adds the cross-encoder to hybrid.
- **Evidence gate:** explicitly named inactive provisions are refused first.
  Each mode uses its strongest raw evidence score among the first five
  candidates (hybrid checks lexical evidence and cosine similarity). Thresholds are fitted only on dev with a 10% false-refusal cap (`make calibrate`; [protocol](evals/calibration.md)).
- **Optional generation:** validates exact citation strings and refuses invalid
  output. A citation alone does not prove a claim; a separate model judge checks sentence-level support in the evaluation.

### Corpus and rights

Official ELI consolidated texts retrieved 2026-12-02 include the [Housing Cooperatives Act](https://api.sejm.gov.pl/eli/acts/DU/2026/889/text/T/D20260889L.pdf), [Cooperative Law](https://api.sejm.gov.pl/eli/acts/DU/2026/521/text/T/D20260521L.pdf) and [Ownership of Premises Act](https://api.sejm.gov.pl/eli/acts/DU/2026/232/text/T/D20260232L.pdf).
The [manifest](corpus/manifest.json) records sources, dates and hashes. [Article 4(1)](https://api.sejm.gov.pl/eli/acts/DU/2025/24/text.pdf) excludes normative acts from copyright. MIT covers the code. Refresh with `make fetch` (curl, pdftotext) and `make index`.

## Results

![Actual independent routing and evidence funnel measurements](docs/img/03-routing-funnel.png)
*Reproduce with `make route-funnel`: two out-of-scope questions still pass, and 11 in-scope questions are wrongly refused.*

The samples are small; these are retrieval and refusal results, not legal-answer accuracy. See [confidence intervals](docs/stage-d.md#small-sample-uncertainty).

Apple Silicon laptop, CPU, Python 3.11; measured 2026-12-02.
Index: 946 fragments, 813 searchable and 133 inactive (`make index`).
Baseline suite: 74 passed (`make test`). Test split: 32 in-scope questions and 8 expected refusals.

| Variant | Hit@5 | MRR@10 |
|---|---:|---:|
| bm25 | 78.12% | 0.6047 |
| dense | 78.12% | 0.7540 |
| hybrid | 87.50% | 0.7682 |
| hybrid+rerank | 90.62% | 0.8516 |

The reranker also helps on dev (26 in-scope of 46 questions): Hit@5 76.92% → 88.46%, MRR@10 0.6841 → 0.8205 (`make eval`, `dev_metrics` in `results/ablation.json`; dev was used for calibration). It costs about 0.24–0.32 s per question on CPU, and it moves the right article down in 3 measured questions (test q06 2→6, q09 1→4; dev q83 1→2). Six alternative settings did not pass a rule fixed before the dev run, so the default stays: [study and the three cases](docs/rerank-study.md).

| Variant | Correct refusals | False refusals |
|---|---:|---:|
| bm25 | 5/8 | 2/32 |
| dense | 5/8 | 3/32 |
| hybrid | 5/8 | 4/32 |
| hybrid+rerank | 5/8 | 1/32 |

`make eval` reproduces both tables (about 25 s on this laptop, under a minute on a slower desktop CPU). Rankings and decisions repeat across runs. See the [dev and per-kind results](results/ablation.md), [failures](results/failures.md) and [methodology](evals/README.md).
Hybrid+rerank refused 5 of 8 expected refusals, including 0 of 3 false premises. On a separate set of 30 everyday in-scope questions, 11 were wrongly refused (`make route-funnel`).

Refusals look better on dev (18/20) because the thresholds were fitted there and the question types differ: [why dev and test differ](docs/stage-d.md#why-refusals-differ-between-dev-and-test).

- Faithfulness: **not yet measured** — `make faithfulness` (requires API key).
- Estimated answer + judge cost: **$0.74 USD** per test run (Claude Sonnet 4.6,
  scenario, not measurement); reproduce offline with `make faithfulness-estimate`.
  [Assumptions and judge validation](evals/faithfulness.md).

## Security

- The corpus contains public Polish statutes from ELI. See [Corpus and rights](#corpus-and-rights) for sources and licensing. Keep real personal data out of test fixtures.
- Setup installs Python packages from PyPI and download.pytorch.org and downloads models from Hugging Face. `make fetch` downloads official texts from ELI. After setup, `make ask` and `make demo` run offline and unset `ANTHROPIC_API_KEY` for the query process.
- Optional paid generation sends the question and retrieved excerpts to Anthropic. `make faithfulness` generates answers the same way, then sends generated sentences and their cited excerpts to Anthropic for judging. `make judge-check` sends its bundled sentences and excerpts. Supply `ANTHROPIC_API_KEY` through the environment and keep it out of files.
- Git ignores local query and citation records in `traces/queries.jsonl`, the default index in `.cache/index.sqlite`, and the two paid evaluation reports. Keep traces private and delete them when no longer needed.
- The pre-commit configuration includes a gitleaks hook for secret scanning; it runs after `pre-commit install`. CI runs only the offline tests.
- Generated answers must cite the supplied excerpts. The citation check verifies identifiers only. See [Limits](#limits) for client-use prerequisites.

## Limits

- Routing is rule-based and tuned on a small same-author set; see [stage D](docs/stage-d.md).
  It is a narrow, word-based first filter (7/30 out-of-scope refused, 0/30 in-scope
  wrongly refused on the independent set, `make route-check`); the evidence gate is
  the second line. An earlier manual spot check (not reproducible) also found one
  in-scope question routed away ("Czy urlop zarządcy bloku…" went to labour law);
  the rules were not changed to fit it.
- Everyday questions are the main weakness: on the independent set 11 of 30 in-scope
  questions were wrongly refused (`make route-funnel`), against 1 of 32 on the
  held-out test. Thresholds were fitted on dev questions written by the same model
  as the test; the independent set was written separately. The cause is not measured.
- Refusal rates differ between dev and test (18/20 vs 5/8) because thresholds are
  fitted on dev and the kinds of refusal differ; false premises are the weak spot
  (0 of 3 on test); see Results.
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
