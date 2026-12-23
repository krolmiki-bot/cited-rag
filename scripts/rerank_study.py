"""Compare reranking variants on dev; the choice rule is documented in docs/rerank-study.md.

Usage: python scripts/rerank_study.py dev
       python scripts/rerank_study.py test --variant A   (one run, after the choice on dev)
"""
import argparse
import json
import random
import sys
from dataclasses import replace
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cited_rag.calibrate import fit
from cited_rag.config import DB_PATH, REFUSAL_GATES, RRF_K, TOP_K
from cited_rag.embeddings import E5
from cited_rag.evaluate import hit_at_k, load_cases, reciprocal_rank
from cited_rag.gate import features, inactive_reference, passes
from cited_rag.index import connect
from cited_rag.rerank import CrossEncoderReranker
from cited_rag.retrieve import search

# name: (candidates, weight of the hybrid rank in fusion, act title and number in the passage)
VARIANTS = {"A": (20, 0, False), "B0.25": (20, .25, False), "B0.5": (20, .5, False),
            "B1": (20, 1, False), "C": (20, 0, True), "D10": (10, 0, False), "D30": (30, 0, False)}


def order(pool, scores, n, weight):
    head = [replace(h, cross_score=s) for h, s in zip(pool[:n], scores)]
    by_cross = sorted(range(len(head)), key=lambda i: (-head[i].cross_score, i))
    if weight:
        place = {i: r for r, i in enumerate(by_cross, 1)}
        by_cross = sorted(range(len(head)), key=lambda i: (
            -(1 / (RRF_K + place[i]) + weight / (RRF_K + i + 1)), i))
    return [head[i] for i in by_cross] + pool[n:]


def collect(cases, names):
    embedder, model = E5(), CrossEncoderReranker().model
    rows = {name: [] for name in names}
    with connect(DB_PATH) as conn:
        for case in cases:
            q = case["question"]
            pool = search(conn, q, top_k=60, embedder=embedder)
            head = pool[:30]
            scored = {}
            for titled in {VARIANTS[n][2] for n in names}:
                texts = [(f"{h.citation()} " if titled else "") + h.text for h in head]
                scored[titled] = [float(s) for s in model.predict(
                    [(q, t) for t in texts], batch_size=8, show_progress_bar=False)]
            inactive = inactive_reference(conn, q) is not None
            for name in names:
                n, weight, titled = VARIANTS[name]
                hits = order(pool, scored[titled], n, weight)[:10]
                rows[name].append({**case, "ranked": [h.citation() for h in hits],
                                   "hits": hits, "before": [h.citation() for h in pool[:10]],
                                   "scores": features(hits[:TOP_K]), "inactive": inactive})
    return rows


def rank(row, key="ranked"):
    return next((i for i, c in enumerate(row[key], 1) if c in row["expected"]), None)


def report(rows, split):
    base = [r for r in rows["A"] if r["expected"]] if "A" in rows else None
    out = {}
    for name, cases in rows.items():
        rule = fit(cases, "hybrid+rerank") if name == "C" and split == "dev" else REFUSAL_GATES["hybrid+rerank"]
        refused = [r["inactive"] or not passes(r["scores"], rule) for r in cases]
        positive = [r for r in cases if r["expected"]]
        result = {"hit_at_5": mean(hit_at_k(r["expected"], r["ranked"]) for r in positive),
                  "mrr_at_10": mean(reciprocal_rank(r["expected"], r["ranked"]) for r in positive),
                  "correct_refusals": sum(x and not r["expected"] for x, r in zip(refused, cases)),
                  "false_refusals": sum(x and bool(r["expected"]) for x, r in zip(refused, cases)),
                  "gate": rule["thresholds"]["cross_score"]}
        if base and name != "A":
            diff = [reciprocal_rank(r["expected"], r["ranked"]) - reciprocal_rank(b["expected"], b["ranked"])
                    for r, b in zip(positive, base)]
            rng = random.Random(0)
            means = sorted(mean(rng.choices(diff, k=len(diff))) for _ in range(10000))
            result.update(mrr_change=mean(diff), better=sum(d > 0 for d in diff),
                          worse=sum(d < 0 for d in diff), ci90=[means[500], means[9499]],
                          changed={r["id"]: [rank(b), rank(r)] for r, b, d in zip(positive, base, diff) if d})
        result["below_hybrid"] = {r["id"]: [rank(r, "before"), rank(r)] for r in positive
                                  if rank(r, "before") and (rank(r) or 99) > rank(r, "before")}
        out[name] = result
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=("dev", "test"))
    parser.add_argument("--variant", choices=VARIANTS)
    parser.add_argument("--show", nargs="*", default=[], help="case ids to print in detail")
    args = parser.parse_args()
    if args.split == "test" and not args.variant:
        parser.error("test needs the one variant chosen on dev")
    if args.split == "test" and args.variant == "C":
        parser.error("variant C needs its own refusal threshold from dev; it was not chosen, so test does not support it")
    names = [args.variant] if args.variant else list(VARIANTS)
    rows = collect([c for c in load_cases() if c["split"] == args.split], names)
    print(json.dumps(report(rows, args.split), ensure_ascii=False, indent=2))
    for r in rows[names[0]]:
        if r["id"] in args.show:
            print(f"\n{r['id']} {r['question']}\nexpected {r['expected']}, before {rank(r, 'before')}, after {rank(r)}")
            for i, h in enumerate(r["hits"], 1):
                print(f"{i}. rerank={h.cross_score:.2f} rrf={h.score:.4f} {h.citation()} {h.text[:400]}")


if __name__ == "__main__":
    main()
