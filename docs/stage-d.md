# Stage D — routing, cost and incremental indexing

Written from scratch for this repo; all three run offline and none changes the
[retrieval metrics](../README.md#results) (`make eval` gives the same Hit@5, MRR@10 and refusal counts).

- **Routing before retrieval.** Questions on topics the system does not cover
  (tax, criminal law, advice in a specific court case, medicine, labour law, ...)
  are refused with a stated reason before any search and before any model call.
  Rules live in [`config/routing.json`](../config/routing.json): a topic rule fires
  only if the question names none of the covered subjects (cooperatives, premises,
  property), so words like "podatek" or "pozew" inside an in-scope question do not
  route it away. The demo shows the line `routed: refused before retrieval`.
  Measure with `make route-check`:
  ```text
  routing dev: 24/24 correct
  in-scope questions routed away: 0/69
  ```
  The 24 dev questions are in [`evals/routing.jsonl`](../evals/routing.jsonl); the 69 are every
  non-out-of-scope question in `evals/cases.jsonl` (dev and test). Limits: the
  routing set and the rules were written by the same author, there is no held-out
  routing test split, and the 24/24 is a fit to dev, not a generalisation estimate.
  A separate frozen routing set ([`evals/routing_independent.jsonl`](../evals/routing_independent.jsonl),
  60 questions, written by a separate AI agent that saw neither the routing rules
  nor the other question sets; SHA-256 committed in `evals/routing_independent.sha256`
  before the original measurement) gives:
  ```text
  routing independent out_of_scope refused before retrieval: 7/30
  routing independent in_scope wrongly refused: 0/30
  ```
  Routing is a deliberately conservative first filter: it wrongly refused 0 of 30
  in-scope questions and stopped 7 of 30 out-of-scope ones before retrieval; the
  other 23 go on to the evidence gate. Small sample: Wilson 95% intervals are
  11.8%–40.9% (7/30) and 0.0%–11.4% (0/30), same one-liner below with `(7,30),(0,30)`.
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

## Small-sample uncertainty

These come from small samples (n=32, n=8, n=3): a signal, not proof. The approximate 95% Wilson interval for Hit@5 is
75.8%–96.8%; for refusals 5/8 it is 30.6%–86.3%, for false premises 0/3 it is 0.0%–56.2%. Reproduce with
`make eval` (counts) and this one-liner (intervals):
```sh
python3 -c "from math import sqrt;z=1.96
for k,n in((29,32),(5,8),(0,3),(7,30),(0,30),(28,30),(11,30)):p=k/n;d=1+z*z/n;c=p+z*z/(2*n);m=z*sqrt(p*(1-p)/n+z*z/(4*n*n));print(f'{k}/{n}: {(c-m)/d:.1%} to {(c+m)/d:.1%}')"
```
These are retrieval results, not legal-answer accuracy.

## Why refusals differ between dev and test

On dev, hybrid+rerank refuses correctly
18/20 (out of scope 14/15, repealed 4/4, false premise 0/1); on test it is 5/8
(out of scope 2/2, repealed 3/3, false premises 0/3). Both come from the
"Correct refusals" rows of `results/ablation.md`, produced by `make eval`. The
thresholds were fitted on dev (`make calibrate`), so dev is a fit, not validation.
The two splits also hold different kinds of refusal: dev is 15 of 20 out-of-scope
questions, test is 3 of 8 false premises. A false premise needs the system to
understand that the question contradicts the law, which a gate based on matching
scores does not do: the cited provision is on topic, so the score passes.
