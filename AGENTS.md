# Coding agent instructions

Run commands from the repository root.

- `make setup`: install local dependencies and download models.
- `make test`: offline regression tests with no API key.
- `make demo`: retrieval-only examples and benchmark summary.
- `make eval`: reproduce retrieval measurements.
- `make calibrate`: propose thresholds on dev only.
- `make route-check`: measure routing of out-of-scope questions (dev routing set; in-scope questions must never be routed away).
- `make route-funnel`: measure the whole refusal path (routing, retrieval, evidence gate) on the frozen independent set; measured once, never tune on it.
- `.venv/bin/python -m cited_rag.cli index --corpus DIR --db FILE`: incremental index, embeds only new or changed fragments.
- `make faithfulness-estimate`: offline estimate of optional API costs.

## Boundaries

The raw JSONL lines with split `test` in `evals/cases.jsonl` are frozen by SHA-256 in `tests/test_evaluate.py`. Never change them or tune on test; thresholds may be proposed only using dev through `make calibrate`. Never store keys in files or commit private query traces. Use bundled public texts or synthetic data. Benchmark numbers in README must come from `results/`; preserve the corpus and model identity when comparing runs.

## Making changes

Add a focused regression test first. Run `make test`, then `make eval` twice and compare non-time metrics, including regressions. Document limits, not just improvements. Do not run paid generation without explicit approval. Routing rules (`config/routing.json`) are tuned only on `evals/routing.jsonl`; `max_usd_per_answer` is in `cited_rag/config.py`.

## Skills and agent

- `add-act`: add an official act, rebuild and verify the index.
- `refresh-results`: rerun the benchmark and reconcile README results.
- `label-checker`: read-only label review except for its report in results.
