# Retrieval evaluation

The 60 Polish questions in `cases.jsonl` were authored by a coding model from the
three bundled acts, without copying an existing benchmark. Each positive label
is an acceptable citation string; any listed citation counts. An empty list
means the premise is unsupported by this snapshot (outside scope, false premise
or a repealed provision). These labels are not independently validated legal advice. During the initial
label audit, q05 gained a second acceptable citation because both acts explicitly
cover the general question; the final ablation was rerun twice with corrected labels.
No model, ranking setting or threshold was selected from test performance.

- `dev`: 20 reserved questions; no thresholds were tuned in this stage.
- `test`: 40 held-out questions (32 positives, 8 expected refusals).
- Hit@5: fraction of positive questions with an acceptable citation among the first
  five fragments. MRR@10: mean inverse rank of the first acceptable citation in
  the first ten fragments, zero if absent.
- Refusal rates: the CLI's unchanged raw-score gate on its first five fragments.
  No API or LLM generation; this is not a faithfulness measurement.
- Timings include retrieval and reranking, excluding initial model loading;
  total elapsed time includes model loading and index check/build.

Run `make setup` once, then `make eval`. The command writes per-question rankings
and metrics to `results/ablation.json`, tables to `results/ablation.md`,
and misses and wrong evidence decisions for the strongest variant (Hit@5,
then MRR@10) to `results/failures.md`. Ranking metrics should repeat; wall-clock
times are hardware-dependent. Do not tune on the test results.
