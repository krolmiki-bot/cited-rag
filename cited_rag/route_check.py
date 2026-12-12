"""Measure routing on the dev and independent sets."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from .config import ROOT
from .evaluate import load_cases
from .route import route


def load_routing(path=ROOT / "evals/routing.jsonl"):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def check(routing_cases, cases, rules=None):
    dev = [c for c in routing_cases if c["split"] == "dev"]
    wrong = [c for c in dev if route(c["question"], rules).routed != c["route"]]
    in_scope = [c for c in cases if c["kind"] != "out_of_scope"]
    away = [c for c in in_scope if route(c["question"], rules).routed]
    out = [c for c in cases if c["kind"] == "out_of_scope"]
    return {"dev_total": len(dev), "dev_correct": len(dev) - len(wrong), "dev_wrong": wrong,
            "in_scope_total": len(in_scope), "in_scope_away": away,
            "out_total": len(out), "out_routed": sum(route(c["question"], rules).routed for c in out)}


INDEPENDENT = "evals/routing_independent.jsonl"
MANIFEST = "evals/routing_independent.sha256"
RESULTS = "results/routing_independent.json"
EXPECTED = ("in_scope", "out_of_scope")


def measure_independent(rows, rules=None):
    """Count routing decisions on the independent set. Uses route() only: no retrieval, no model."""
    out = [r for r in rows if r["expected"] == "out_of_scope"]
    inn = [r for r in rows if r["expected"] == "in_scope"]
    missed = [r["id"] for r in out if not route(r["question"], rules).routed]
    refused = [r["id"] for r in inn if route(r["question"], rules).routed]
    return {"out_of_scope_total": len(out), "out_of_scope_refused": len(out) - len(missed),
            "out_of_scope_not_refused_ids": missed,
            "in_scope_total": len(inn), "in_scope_wrongly_refused": len(refused),
            "in_scope_wrongly_refused_ids": refused}


def independent(dataset=ROOT / INDEPENDENT, manifest=ROOT / MANIFEST, results=ROOT / RESULTS,
                rules=None, *, write_results=True):
    """Print the independent-set lines; return a process exit code (0 = ok or not present)."""
    dataset, manifest, results = Path(dataset), Path(manifest), Path(results)
    if not dataset.exists():
        print("routing independent: not present")
        return 0
    raw = dataset.read_bytes()
    expected = manifest.read_text().split()[:1] if manifest.exists() else []
    if not expected or expected[0].lower() != hashlib.sha256(raw).hexdigest():
        print("routing independent: hash mismatch, not measured")
        return 1
    try:
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        if not rows or any(r["expected"] not in EXPECTED or not r["question"] or not r["id"] for r in rows):
            raise ValueError
        if len({r["id"] for r in rows}) != len(rows):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        print("routing independent: invalid format, not measured")
        return 1
    m = measure_independent(rows, rules)
    print("routing independent out_of_scope refused before retrieval: "
          f"{m['out_of_scope_refused']}/{m['out_of_scope_total']}")
    print(f"routing independent in_scope wrongly refused: {m['in_scope_wrongly_refused']}/{m['in_scope_total']}")
    if write_results:
        results.parent.mkdir(parents=True, exist_ok=True)
        results.write_text(json.dumps(m, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-write", action="store_true", help="Print measurements without updating the results file")
    args = parser.parse_args(argv)
    result = check(load_routing(), load_cases())
    print(f"routing dev: {result['dev_correct']}/{result['dev_total']} correct")
    for case in result["dev_wrong"]:
        print(f"  wrong: {case['id']} expected route={case['route']}")
    print(f"in-scope questions routed away: {len(result['in_scope_away'])}/{result['in_scope_total']}"
          " (evals/cases.jsonl, dev and test; includes repealed and false-premise questions)")
    for case in result["in_scope_away"]:
        print(f"  routed away: {case['id']}")
    print(f"info: out-of-scope questions in evals/cases.jsonl routed: {result['out_routed']}/{result['out_total']}"
          " (not used for tuning; the evidence gate handles the rest)")
    independent_code = independent(write_results=not args.no_write)
    return 1 if result["in_scope_away"] or independent_code else 0


if __name__ == "__main__":
    sys.exit(main())
