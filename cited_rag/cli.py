"""Build an index, ask one question, or run a no-key demo."""
import argparse
from .answer import answer
from .config import DB_PATH
from .embeddings import E5
from .index import build_index, connect, ensure_index
from .retrieve import search
from .rerank import CrossEncoderReranker

DEMO_QUESTIONS = [
    "Celem spółdzielni mieszkaniowej jest zaspokajanie jakich potrzeb?",
    "Co powinien określać statut spółdzielni, w tym oznaczenie nazwy i siedziby?",
    "Kiedy i w jakiej formie zarząd zawiadamia każdego właściciela lokalu o terminie zebrania?",
    "Jaka jest temperatura fotosfery Słońca?",
]


def run_question(conn, question, mode, embedder, retrieval_only=False, reranker=None):
    hits = search(conn, question, mode=mode, embedder=embedder, reranker=reranker)
    result = answer(question, hits, retrieval_only=retrieval_only, conn=conn,
                    variant="hybrid+rerank" if reranker else mode)
    print(f"\nQ: {question}\n{result.text}")
    if result.supported:
        for hit in result.hits[:3]:
            print(f"  {hit.citation()}\n  {hit.text[:220]}{'…' if len(hit.text) > 220 else ''}")
            print(f"  score={hit.score:.4f}; bm25={hit.bm25}; cosine={hit.cosine}")
    return result


def demo(conn, embedder, mode="hybrid", reranker=None):
    return [run_question(conn, q, mode, embedder, retrieval_only=True, reranker=reranker) for q in DEMO_QUESTIONS]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("index")
    for command in ("ask", "demo"):
        p = sub.add_parser(command)
        p.add_argument("--mode", choices=("bm25", "dense", "hybrid"), default="hybrid")
        p.add_argument("--rerank", action="store_true", help="Rerank hybrid candidates on CPU")
        if command == "ask":
            p.add_argument("question")
            p.add_argument("--retrieval-only", action="store_true")
    args = parser.parse_args()
    embedder = E5()
    if args.command == "index":
        build_index(embedder=embedder)
        return
    if args.rerank and args.mode != "hybrid":
        parser.error("--rerank requires --mode hybrid")
    reranker = CrossEncoderReranker() if args.rerank else None
    ensure_index(embedder=embedder)
    with connect(DB_PATH) as conn:
        if args.command == "demo":
            demo(conn, embedder, args.mode, reranker)
        else:
            run_question(conn, args.question, args.mode, embedder, args.retrieval_only, reranker)


if __name__ == "__main__":
    main()
