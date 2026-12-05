"""Measure the whole refusal funnel on the frozen independent routing set.

Same decision path as `cli ask --rerank --retrieval-only`: route(), then hybrid+rerank
search, then answer() with retrieval_only=True (inactive-article check and evidence gate).
No model call, no key.
"""
import hashlib
import json
from pathlib import Path

from .answer import answer
from .config import ROOT
from .route import route

DATASET = "evals/routing_independent.jsonl"
MANIFEST = "evals/routing_independent.sha256"
RESULTS = "results/routing_funnel.json"
VARIANT = "hybrid+rerank"
EXPECTED = ("in_scope", "out_of_scope")


def decide(question, search_fn, answer_fn=answer, route_fn=route):
    """Return 'routing' (refused before retrieval), 'evidence' (refused after retrieval) or 'accepted'."""
    if route_fn(question).routed:
        return "routing"
    hits = search_fn(question)
    return "accepted" if answer_fn(question, hits).supported else "evidence"


def measure_funnel(rows, search_fn, answer_fn=answer, route_fn=route):
    decisions = {r["id"]: decide(r["question"], search_fn, answer_fn, route_fn) for r in rows}
    out = [r["id"] for r in rows if r["expected"] == "out_of_scope"]
    inn = [r["id"] for r in rows if r["expected"] == "in_scope"]
    by_routing = [i for i in out if decisions[i] == "routing"]
    by_evidence = [i for i in out if decisions[i] == "evidence"]
    refused_in = [i for i in inn if decisions[i] != "accepted"]
    return {"out_of_scope_total": len(out),
            "out_of_scope_refused_by_routing": len(by_routing),
            "out_of_scope_refused_by_routing_ids": by_routing,
            "out_of_scope_refused_by_evidence_gate_ids": by_evidence,
            "out_of_scope_refused_total": len(by_routing) + len(by_evidence),
            "out_of_scope_not_refused_ids": [i for i in out if decisions[i] == "accepted"],
            "in_scope_total": len(inn),
            "in_scope_refused_total": len(refused_in),
            "in_scope_refused_ids": refused_in,
            "in_scope_accepted_ids": [i for i in inn if decisions[i] == "accepted"]}


def load_verified(dataset, manifest):
    """Return rows, or None after printing why the set cannot be measured."""
    dataset, manifest = Path(dataset), Path(manifest)
    raw = dataset.read_bytes()
    expected = manifest.read_text().split()[:1] if manifest.exists() else []
    if not expected or expected[0].lower() != hashlib.sha256(raw).hexdigest():
        print("routing funnel: hash mismatch, not measured")
        return None
    try:
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        if (not rows or any(r["expected"] not in EXPECTED or not r["question"] or not r["id"] for r in rows)
                or len({r["id"] for r in rows}) != len(rows)):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        print("routing funnel: invalid format, not measured")
        return None
    return rows


def funnel(search_fn, answer_fn=answer, route_fn=route, dataset=ROOT / DATASET,
           manifest=ROOT / MANIFEST, results=ROOT / RESULTS):
    """Print the three funnel lines and write the results file; return a process exit code."""
    rows = load_verified(dataset, manifest)
    if rows is None:
        return 1
    m = measure_funnel(rows, search_fn, answer_fn, route_fn)
    n_out, n_in = m["out_of_scope_total"], m["in_scope_total"]
    print(f"routing funnel out_of_scope refused by routing: {m['out_of_scope_refused_by_routing']}/{n_out}")
    print("routing funnel out_of_scope refused by routing or evidence gate: "
          f"{m['out_of_scope_refused_total']}/{n_out}")
    print(f"routing funnel in_scope refused by routing or evidence gate: {m['in_scope_refused_total']}/{n_in}")
    results = Path(results)
    results.parent.mkdir(parents=True, exist_ok=True)
    results.write_text(json.dumps(m, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


def main():
    from .embeddings import E5
    from .index import connect, ensure_index
    from .config import DB_PATH
    from .rerank import CrossEncoderReranker
    from .retrieve import search
    embedder = E5()
    reranker = CrossEncoderReranker()
    ensure_index(embedder=embedder)
    with connect(DB_PATH) as conn:
        def search_fn(question):
            return search(conn, question, mode="hybrid", embedder=embedder, reranker=reranker)

        def answer_fn(question, hits):
            return answer(question, hits, retrieval_only=True, conn=conn, variant=VARIANT)
        return funnel(search_fn, answer_fn)


if __name__ == "__main__":
    raise SystemExit(main())
