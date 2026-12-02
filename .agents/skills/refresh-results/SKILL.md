---
name: refresh-results
description: Reproduce retrieval results and update README from measured artifacts without tuning on the frozen test split.
---

# Refresh results

1. Read `AGENTS.md` and `evals/README.md`. Verify the corpus and model configuration match the benchmark under comparison. Run `make setup` if necessary and `make test`.
2. Save the previous result for comparison (use Git HEAD when clean). Run `make eval` twice and compare all non-time values between runs.
3. Inspect `git diff results/` and read `results/ablation.json`, `results/ablation.md` and `results/failures.md`.
4. Update benchmark numbers in `README.md` only from results artifacts, preserving denominators, scope and measurement conditions. Do not claim faithfulness from retrieval. If a number drops, explain the regression and record the failure in Limits; do not hide it. If corpus scope changed, stop before replacing baseline results.
5. Never tune on test. Use `make calibrate` only for dev threshold proposals. Report diffs and reproducibility; do not publish.
