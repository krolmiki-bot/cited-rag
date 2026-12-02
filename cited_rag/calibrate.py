"""Fit refusal gates exclusively on development cases."""
import itertools
import json
import math

from .evaluate import collect, load_cases, VARIANTS
from .gate import passes


def cutoffs(rows, field):
    values = [r["scores"][field] for r in rows if r["scores"][field] is not None]
    return sorted({-1e9, *(math.floor(v * 1e6) / 1e6 for v in values),
                   (math.ceil(max(values) * 1e6) + 1) / 1e6} if values else {-1e9})


def fit(rows, variant):
    fields = {"bm25": ["bm25"], "dense": ["cosine"],
              "hybrid": ["bm25", "cosine"], "hybrid+rerank": ["cross_score"]}[variant]
    positive = sum(bool(r["expected"]) for r in rows)
    candidates = []
    for thresholds in itertools.product(*(cutoffs(rows, f) for f in fields)):
        for op in ("and", "or") if len(fields) > 1 else ("and",):
            rule = {"operator": op, "thresholds": dict(zip(fields, thresholds))}
            decisions = [r["inactive"] or not passes(r["scores"], rule) for r in rows]
            false = sum(d and bool(r["expected"]) for d, r in zip(decisions, rows))
            correct = sum(d and not r["expected"] for d, r in zip(decisions, rows))
            if false <= .1 * positive:
                candidates.append((-correct, false, op, thresholds, rule))
    if not candidates:
        raise ValueError(f"No feasible gate for {variant}")
    return min(candidates, key=lambda c: c[:4])[-1]


def main():
    rows = collect([c for c in load_cases() if c["split"] == "dev"])
    print(json.dumps({v: fit(rows[v], v) for v in VARIANTS}, indent=2))


if __name__ == "__main__":
    main()
