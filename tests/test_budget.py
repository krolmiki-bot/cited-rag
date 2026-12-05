"""Stage D: per-answer cost limit, estimated offline before the model call."""
import json
from types import SimpleNamespace

import pytest

from cited_rag import cli
from cited_rag.answer import answer
from cited_rag.config import COST_LIMITS
from cited_rag.estimate import generation_cost_usd
from cited_rag.retrieve import Hit

HIT = Hit(1, "Synthetic act", "1", None, None, "Evidence text. " * 20, .1, 5, .95)


def counting_client(payload=None):
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        body = payload or {"claims": [{"text": "Claim.", "citations": [HIT.citation()]}]}
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(body))],
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=200))
    return SimpleNamespace(messages=SimpleNamespace(create=create), calls=calls)


def test_cost_limit_configured_and_estimate_is_offline():
    assert COST_LIMITS["max_usd_per_answer"] > 0
    estimate = generation_cost_usd("question", [HIT])
    assert 0 < estimate < COST_LIMITS["max_usd_per_answer"]  # default limit leaves normal answers alone
    assert generation_cost_usd("question", [HIT] * 5) > estimate  # grows with the excerpts sent


def test_cost_limit_below_limit_calls_model():
    client = counting_client()
    result = answer("question", [HIT], client=client, max_usd_per_answer=1.0)
    assert len(client.calls) == 1
    assert result.reason == "generated" and result.supported
    assert 0 < result.estimate_usd < result.max_usd == 1.0


def test_cost_limit_above_limit_makes_zero_calls_and_shows_provisions_only():
    client = counting_client()
    result = answer("question", [HIT], client=client, max_usd_per_answer=1e-6)
    assert client.calls == []
    assert result.supported and result.reason == "cost_limit" and result.hits == [HIT]
    assert "max_usd_per_answer" in result.text and "model nie został wywołany" in result.text
    assert result.claims == ()


def test_cost_limit_estimate_and_limit_in_trace(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "search", lambda *a, **kw: [HIT])
    client = counting_client()
    cli.run_question(None, "question", "hybrid", None, client=client, trace_dir=tmp_path,
                     max_usd_per_answer=1e-6)
    cli.run_question(None, "question", "hybrid", None, client=client, trace_dir=tmp_path,
                     max_usd_per_answer=1.0)
    over, under = [json.loads(l) for l in (tmp_path / "queries.jsonl").read_text().splitlines()]
    assert over["reason"] == "cost_limit" and over["usage"] == [] and over["cost_usd"] == 0
    assert over["estimate_usd"] > over["max_usd_per_answer"] == 1e-6
    assert under["reason"] == "generated" and under["cost_usd"] == pytest.approx(.006)
    assert under["estimate_usd"] < under["max_usd_per_answer"] == 1.0
    assert len(client.calls) == 1
    assert "Limit kosztu" in capsys.readouterr().out


def test_cost_limit_applies_after_the_evidence_gate():
    client = counting_client()
    result = answer("question", [], client=client, max_usd_per_answer=1e-6)  # no evidence: gate refuses first
    assert result.reason == "gate" and client.calls == []
