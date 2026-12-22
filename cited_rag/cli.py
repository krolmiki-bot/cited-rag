"""Build an index, ask one question, or run a no-key demo."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from .trace import hit_record, write_trace, show_trace
from .answer import answer, routed_answer
from .config import CORPUS, DB_PATH, ROOT
from .embeddings import E5
from .index import build_index, connect, ensure_index, update_index
from .retrieve import search
from .rerank import CrossEncoderReranker
from .route import route

DEMO_QUESTIONS = [
    "Po co w ogóle istnieje spółdzielnia mieszkaniowa?",
    "Co powinien określać statut spółdzielni, w tym oznaczenie nazwy i siedziby?",
    "Kiedy i w jakiej formie zarząd zawiadamia każdego właściciela lokalu o terminie zebrania?",
    "Jaka jest temperatura fotosfery Słońca?",
]


def run_question(conn, question, mode, embedder, retrieval_only=False, reranker=None,
                 *, client=None, trace_dir=None, max_usd_per_answer=None):
    start = perf_counter()
    variant = "hybrid+rerank" if reranker else mode
    decision = route(question)
    if decision.routed:
        # Routed before retrieval: no search, no model call, nothing to pay for.
        result = routed_answer(decision)
        elapsed = perf_counter() - start
        identifier = write_trace({
            "question": question, "mode": variant, "hits": [], "decision": "refusal", "reason": "routed",
            "route": {"topic": decision.topic, "matched": decision.matched, "reason": decision.reason},
            "decision_citations": [], "seconds": {"routing": elapsed, "total": elapsed},
            "usage": [], "cost_usd": 0}, trace_dir)
        print(f"\nQ: {question}\n{result.text}")
        print(f"routed: refused before retrieval (topic: {decision.topic}; reason: {decision.reason})")
        print(f"Trace: {identifier}")
        return result
    hits = []
    usage = []
    timings = {}
    result = None
    answer_start = None
    try:
        hits = search(conn, question, mode=mode, embedder=embedder, reranker=reranker)
        timings["retrieval"] = perf_counter() - start
        answer_start = perf_counter()
        result = answer(question, hits, retrieval_only=retrieval_only, conn=conn,
                        variant=variant, client=client, usage_log=usage,
                        max_usd_per_answer=max_usd_per_answer)
        timings["answer"] = perf_counter() - answer_start
    finally:
        if "retrieval" not in timings:
            timings["retrieval"] = perf_counter() - start
        if answer_start is not None and "answer" not in timings:
            timings["answer"] = perf_counter() - answer_start
        timings["total"] = perf_counter() - start
        record = {"question": question, "mode": variant,
                  "hits": [hit_record(h, i) for i, h in enumerate(hits, 1)],
                  "decision": ("supported" if result.supported else "refusal") if result else "error",
                  "reason": result.reason if result else "execution_error",
                  "decision_citations": [{"citation": h.citation(), "source_url": h.source_url()}
                                         for h in result.hits] if result else [],
                  "seconds": timings, "usage": usage,
                  "estimate_usd": result.estimate_usd if result else None,
                  "max_usd_per_answer": result.max_usd if result else None,
                  "cost_usd": (sum(u["cost_usd"] for u in usage) if all(u is not None for u in usage)
                               and result is not None else None)}
        identifier = write_trace(record, trace_dir)
        if result is None:
            print(f"\nQ: {question}\nTrace: {identifier}")
    text = result.text
    # Generated claims and inactive-refusal messages can contain citations.
    for citation, url in {h.citation(): h.source_url() for h in result.hits}.items():
        if url:
            text = text.replace(citation, f"{citation} ({url})")
    print(f"\nQ: {question}\n{text}")
    if result.supported:
        shown = result.hits[:3]
        reranked = any(hit.cross_score is not None for hit in shown)
        if reranked:
            print("  Order: reranker score (rerank=), highest first; score= is the search score before reranking.")
        for hit in shown:
            print(f"  {hit.citation()} {hit.source_url() or ''}\n  {hit.text[:220]}{'…' if len(hit.text) > 220 else ''}")
            line = f"  score={hit.score:.4f}; bm25={hit.bm25}; cosine={hit.cosine}"
            if hit.cross_score is not None:
                line += f"; rerank={hit.cross_score:.3f}"
            print(line)
    print(f"Trace: {identifier}")
    return result


def demo(conn, embedder, mode="hybrid", reranker=None):
    return [run_question(conn, q, mode, embedder, retrieval_only=True, reranker=reranker) for q in DEMO_QUESTIONS]


def print_benchmark(variant):
    data = json.loads((ROOT / "results/ablation.json").read_text())
    m = data["metrics"][variant]
    n, r = m["in_scope"], m["refusal_cases"]
    print(f"Test benchmark ({variant}, make eval): Hit@5 {round(m['hit_at_5'] * n)}/{n}; "
          f"MRR@10 {m['mrr_at_10']:.4f}; correct refusals {round(m['correct_refusal'] * r)}/{r}; "
          f"false refusals {round(m['false_refusal'] * n)}/{n}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    index = sub.add_parser("index")
    index.add_argument("--corpus", type=Path, help="Act directory with manifest.json; indexes incrementally")
    index.add_argument("--db", type=Path, help="Index file to create or update")
    trace = sub.add_parser("trace").add_subparsers(dest="trace_command", required=True)
    trace.add_parser("show").add_argument("id")
    for command in ("ask", "demo"):
        p = sub.add_parser(command)
        p.add_argument("--mode", choices=("bm25", "dense", "hybrid"), default="hybrid")
        p.add_argument("--rerank", action="store_true", help="Rerank hybrid candidates on CPU")
        if command == "ask":
            p.add_argument("question")
            p.add_argument("--retrieval-only", action="store_true")
    args = parser.parse_args()
    if args.command == "trace":
        return 0 if show_trace(args.id) else 1
    embedder = E5()
    if args.command == "index":
        if args.corpus is None and args.db is None:
            build_index(embedder=embedder)
        else:
            update_index(args.db or DB_PATH, args.corpus or CORPUS, embedder)
        return
    if args.rerank and args.mode != "hybrid":
        parser.error("--rerank requires --mode hybrid")
    prepare_start = perf_counter()
    try:
        reranker = CrossEncoderReranker() if args.rerank else None
        ensure_index(embedder=embedder)
    except Exception:
        if args.command == "ask":
            elapsed = perf_counter() - prepare_start
            identifier = write_trace({"question": args.question,
                "mode": "hybrid+rerank" if args.rerank else args.mode,
                "hits": [], "decision": "error", "reason": "index_preparation_error",
                "decision_citations": [], "seconds": {"index_preparation": elapsed, "total": elapsed},
                "usage": [], "cost_usd": 0})
            print(f"Trace: {identifier}")
        raise
    with connect(DB_PATH) as conn:
        if args.command == "demo":
            demo(conn, embedder, args.mode, reranker)
            print_benchmark("hybrid+rerank" if reranker else args.mode)
        else:
            run_question(conn, args.question, args.mode, embedder, args.retrieval_only, reranker)


if __name__ == "__main__":
    raise SystemExit(main())
