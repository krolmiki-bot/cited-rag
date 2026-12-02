# Coding agent instructions

Run commands from the repository root.

- `make setup`: install local dependencies and download models.
- `make test`: offline regression tests with no API key.
- `make demo`: retrieval-only examples and benchmark summary.
- `make eval`: reproduce retrieval measurements.
- `make calibrate`: propose thresholds on dev only.
- `make faithfulness-estimate`: offline estimate of optional API costs.

## Boundaries

The raw JSONL lines with split `test` in `evals/cases.jsonl` are frozen by SHA-256 in `tests/test_evaluate.py`. Never change them or tune on test; thresholds may be proposed only using dev through `make calibrate`. Never store keys in files or commit private query traces. Use bundled public texts or synthetic data. Benchmark numbers in README must come from `results/`; preserve the corpus and model identity when comparing runs.

## Making changes

Add a focused regression test first. Run `make test`, then `make eval` twice and compare non-time metrics, including regressions. Document limits, not just improvements. Do not run paid generation without explicit approval.

## Skills and agent

- `add-act`: add an official act, rebuild and verify the index.
- `refresh-results`: rerun the benchmark and reconcile README results.
- `label-checker`: read-only label review except for its report in results.
