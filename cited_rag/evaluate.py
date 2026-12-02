"""Evaluate labeled retrieval and the unchanged retrieval-only refusal gate."""
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from .answer import answer
from .config import ROOT, DB_PATH, TOP_K, BM25_THRESHOLD, DENSE_THRESHOLD
from .embeddings import E5
from .index import connect, ensure_index
from .rerank import CrossEncoderReranker
from .retrieve import search

VARIANTS = ("bm25", "dense", "hybrid", "hybrid+rerank")


def load_cases(path=ROOT / "evals/cases.jsonl"):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def hit_at_k(expected, ranked, k=5):
    return int(bool(set(expected).intersection(ranked[:k])))


def reciprocal_rank(expected, ranked, k=10):
    return next((1 / rank for rank, citation in enumerate(ranked[:k], 1)
                 if citation in expected), 0.0)


def summarize(rows):
    positive = [r for r in rows if r["expected"]]
    negative = [r for r in rows if not r["expected"]]
    return {
        "questions": len(rows),
        "in_scope": len(positive),
        "refusal_cases": len(negative),
        "hit_at_5": mean(hit_at_k(r["expected"], r["ranked"]) for r in positive),
        "mrr_at_10": mean(reciprocal_rank(r["expected"], r["ranked"]) for r in positive),
        "correct_refusal": mean(r["refused"] for r in negative),
        "false_refusal": mean(r["refused"] for r in positive),
        "seconds_per_question": mean(r["seconds"] for r in rows),
    }


def tables(metrics):
    lines = ["| Variant | Hit@5 | MRR@10 | Questions (in scope / total) | s/question |",
             "|---|---:|---:|---:|---:|"]
    for name, m in metrics.items():
        lines.append(f"| {name} | {m['hit_at_5']:.2%} | {m['mrr_at_10']:.4f} | "
                     f"{m['in_scope']} / {m['questions']} | {m['seconds_per_question']:.3f} |")
    lines += ["", "| Variant | Correct refusals (out of scope / false premise / repealed) | False refusals (in scope) |",
              "|---|---:|---:|"]
    for name, m in metrics.items():
        lines.append(f"| {name} | {m['correct_refusal']:.2%} ({m['refusal_cases']} cases) | "
                     f"{m['false_refusal']:.2%} ({m['in_scope']} cases) |")
    return "\n".join(lines)


def failures(best, rows):
    lines = [f"# Failures — {best}", "",
             "Best variant by Hit@5, then MRR@10 (descriptive, not model selection).",
             "Includes retrieval misses and incorrect evidence-gate decisions.", ""]
    for r in rows:
        misses = r["expected"] and not hit_at_k(r["expected"], r["ranked"])
        wrong_gate = r["refused"] == bool(r["expected"])
        if not (misses or wrong_gate):
            continue
        reason = ", ".join(x for x, flag in (("Hit@5 miss", misses), ("wrong refusal decision", wrong_gate)) if flag)
        lines.extend([f"## {r['id']} — {reason}", "", r["question"], "",
                      "Expected: " + ("; ".join(r["expected"]) or "refusal"),
                      "Observed: " + ("refusal" if r["refused"] else "accepted"),
                      "Top five: " + ("; ".join(r["ranked"][:5]) or "none"), ""])
    return "\n".join(lines)


def evaluate(conn, cases, embedder, reranker):
    all_rows = {}
    for variant in VARIANTS:
        rows = []
        for case in cases:
            start = perf_counter()
            hits = search(conn, case["question"], mode=variant.split("+")[0],
                          top_k=10, embedder=embedder,
                          reranker=reranker if variant.endswith("+rerank") else None)
            # Evaluate the same TOP_K evidence gate used by the CLI, not ten hits.
            refused = not answer(case["question"], hits[:TOP_K], retrieval_only=True).supported
            rows.append({**case, "ranked": [hit.citation() for hit in hits],
                         "refused": refused, "seconds": perf_counter() - start})
        all_rows[variant] = rows
    return all_rows


def main():
    start = perf_counter()
    cases = [c for c in load_cases() if c["split"] == "test"]
    embedder = E5()
    reranker = CrossEncoderReranker()
    ensure_index(embedder=embedder)
    # Load both models before timing individual queries.
    embedder.model()
    reranker.model
    with connect(DB_PATH) as conn:
        rows = evaluate(conn, cases, embedder, reranker)
    metrics = {v: summarize(r) for v, r in rows.items()}
    best = max(metrics, key=lambda v: (metrics[v]["hit_at_5"], metrics[v]["mrr_at_10"]))
    elapsed = perf_counter() - start
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    table = tables(metrics)
    (results / "ablation.md").write_text("# Test split ablation\n\n" + table +
        f"\n\nElapsed: {elapsed:.2f} s (includes loading and index check/build).\n")
    (results / "ablation.json").write_text(json.dumps(
        {"split": "test", "thresholds": {"bm25": BM25_THRESHOLD, "dense": DENSE_THRESHOLD},
         "elapsed_seconds": elapsed, "metrics": metrics, "best": best, "cases": rows},
        ensure_ascii=False, indent=2) + "\n")
    (results / "failures.md").write_text(failures(best, rows[best]))
    print(table)
    print(f"Elapsed: {elapsed:.2f} s; results written to results/")


if __name__ == "__main__":
    main()
