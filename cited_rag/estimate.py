"""Offline, scenario-based cost estimate using actual retrieved prompt lengths."""
import json
from math import ceil

from .answer import SYSTEM_PROMPT, answer, answer_payload
from .config import DB_PATH, PRICES
from .evaluate import load_cases
from .faithfulness import JUDGE_PROMPT, JUDGE_SCHEMA
from .llm import model_name, Usage
from .retrieve import search

ASSUMED_SENTENCES = 3
SENTENCE_CHARS = 180
REASON_CHARS = 120
FRAMING_TOKENS = 100


def estimated_tokens(value):
    # Polish UTF-8 bytes / 3 as a rough heuristic, not an API tokenizer.
    return ceil(len(json.dumps(value, ensure_ascii=False).encode("utf-8")) / 3)


def prompt_tokens(system, payload, schema=None):
    return FRAMING_TOKENS + estimated_tokens(system) + estimated_tokens(payload) + (
        estimated_tokens(schema) if schema else 0)


def generation_tokens(payload, hits):
    """Scenario used everywhere: three sentences, each citing all returned excerpts."""
    claim = {"text": "x" * SENTENCE_CHARS, "citations": [h.citation() for h in hits]}
    return (prompt_tokens(SYSTEM_PROMPT, payload),
            min(1024, estimated_tokens({"claims": [claim] * ASSUMED_SENTENCES})))


def generation_cost_usd(question, hits):
    """Offline estimate (no network) of one generation call, before it is made."""
    input_tokens, output_tokens = generation_tokens(answer_payload(question, hits), hits)
    return Usage(model_name(), input_tokens, output_tokens).as_dict()["cost_usd"]


def estimate(conn, cases, embedder, reranker):
    generation_calls = judge_calls = input_tokens = output_tokens = 0
    for case in cases:
        if case["split"] != "test":
            continue
        hits = search(conn, case["question"], embedder=embedder, reranker=reranker)
        result = answer(case["question"], hits, retrieval_only=True, conn=conn, variant="hybrid+rerank")
        if not result.supported:
            continue
        payload = answer_payload(case["question"], hits)
        # Scenario: every gate-accepted question generates three sentences,
        # each citing all returned excerpts. Actual generation may refuse.
        sentence = "x" * SENTENCE_CHARS
        generation_calls += 1
        judge_calls += ASSUMED_SENTENCES
        generated_in, generated_out = generation_tokens(payload, hits)
        input_tokens += generated_in
        output_tokens += generated_out
        input_tokens += ASSUMED_SENTENCES * prompt_tokens(
            JUDGE_PROMPT, {"sentence": sentence, "excerpts": payload["excerpts"]}, JUDGE_SCHEMA)
        output_tokens += ASSUMED_SENTENCES * min(256, estimated_tokens(
            {"covered": True, "reason": "x" * REASON_CHARS}))
    model = model_name()
    return {"estimate_only": True, "generation_calls": generation_calls, "judge_calls": judge_calls,
            "total_calls": generation_calls + judge_calls,
            "assumptions": {"sentences_per_accepted_question": ASSUMED_SENTENCES,
                            "sentence_chars": SENTENCE_CHARS, "judge_reason_chars": REASON_CHARS,
                            "framing_tokens_per_call": FRAMING_TOKENS,
                            "token_heuristic": "ceil(UTF-8 JSON bytes / 3)"},
            "rates_usd_per_million": PRICES[model], **Usage(model, input_tokens, output_tokens).as_dict()}


def main():
    # Only local retrieval; never instantiate an API client or load a key.
    from .embeddings import E5
    from .index import connect, ensure_index
    from .rerank import CrossEncoderReranker
    embedder = E5()
    ensure_index(embedder=embedder)
    with connect(DB_PATH) as conn:
        print(json.dumps(estimate(conn, load_cases(), embedder, CrossEncoderReranker()), indent=2))


if __name__ == "__main__":
    main()
