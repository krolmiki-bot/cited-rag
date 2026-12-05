"""Measure routing on the dev routing set and verify in-scope questions are never routed away."""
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


def main():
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
    return 1 if result["in_scope_away"] else 0


if __name__ == "__main__":
    sys.exit(main())
