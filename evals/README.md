# Retrieval evaluation

The Polish questions in `cases.jsonl` were authored by a coding model from the
three bundled acts and general out-of-scope topics, without copying an existing
benchmark. Each positive label is an acceptable citation string; any listed
citation counts. An empty list means the premise is unsupported by this snapshot
(outside scope, false premise or a repealed provision). Labels are not independently
validated legal advice.

Stage B2 preserves the 40 original test lines byte for byte (including newlines;
SHA-256 checked by `make test`). It appends 26 dev questions: 13 out of scope,
3 repealed and 10 in-scope paraphrases. The resulting split is:

| Kind | Dev | Test |
|---|---:|---:|
| direct | 4 | 14 |
| paraphrase | 22 | 18 |
| out_of_scope | 15 | 2 |
| false_premise | 1 | 3 |
| repealed | 4 | 3 |
| Total | 46 | 40 |

- Hit@5: fraction of positive questions with an acceptable citation among the
  first five fragments. MRR@10: mean inverse rank of the first acceptable citation
  in the first ten, zero if absent. These measure ranking before gating.
- Refusal rates: the CLI's calibrated mode-specific gate on the first five
  fragments, plus the explicit inactive-provision check. The historical comparator
  is the Stage A gate (max BM25 ≥ 2.0 or max cosine ≥ 0.82, no inactive check).
- No API or LLM generation; this is not a faithfulness measurement.
- Timings include retrieval and reranking, excluding initial model loading;
  total elapsed time includes both splits, model loading and index check/build.

Run `make setup` once, then `make calibrate` to reproduce the dev-only threshold
selection ([protocol](calibration.md)); the command prints proposed configuration,
not edits to source files. `make eval` writes per-question rankings, scores and
decisions to `results/ablation.json`, tables to `results/ablation.md`, and test
misses and wrong evidence decisions for the strongest ranking variant to
`results/failures.md`. Non-time metrics should repeat; times vary.
Dev results are calibration results, not independent validation. Do not tune on test.
