import json
import subprocess
import os
from types import SimpleNamespace

import pytest

from cited_rag import cli, faithfulness
from cited_rag.answer import Answer, answer
from cited_rag.llm import Usage
from cited_rag.retrieve import Hit


def fake_client(*payloads):
    iterator = iter(payloads)
    calls = []
    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(next(iterator)))],
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=200))
    return SimpleNamespace(messages=SimpleNamespace(create=create), calls=calls)


def test_price():
    assert Usage("claude-sonnet-4-6", 1000, 200).as_dict()["cost_usd"] == pytest.approx(.006)


def test_trace(monkeypatch, tmp_path, capsys):
    hit = Hit(1, "Synthetic act", "1", None, None, "Evidence.", .1, 5, .95)
    monkeypatch.setattr(cli, "search", lambda *a, **kw: [hit])
    client = fake_client({"claims": [{"text": "One sentence.", "citations": [hit.citation()]}]})
    result = cli.run_question(None, "question", "hybrid", None, client=client, trace_dir=tmp_path)
    assert result.supported
    rows = (tmp_path / "queries.jsonl").read_text().splitlines()
    assert len(rows) == 1
    row = json.loads(rows[0])
    assert row["decision"] == "supported"
    assert row["hits"][0]["citation"] == hit.citation()
    assert row["hits"][0]["rank"] == 1
    assert row["usage"][0]["input_tokens"] == 1000
    assert row["cost_usd"] == pytest.approx(.006)
    assert row["seconds"]["total"] >= row["seconds"]["retrieval"]
    assert cli.show_trace(row["id"], tmp_path)
    assert row["id"] in capsys.readouterr().out


def test_refusal_trace(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "search", lambda *a, **kw: [])
    cli.run_question(None, "question", "hybrid", None, retrieval_only=True, trace_dir=tmp_path)
    row = json.loads((tmp_path / "queries.jsonl").read_text())
    assert row["decision"] == "refusal"
    assert row["cost_usd"] == 0


def test_judge_sentences_and_only_cited_excerpts():
    hit = Hit(1, "Act", "1", None, None, "Evidence.", .1, 5, .95)
    other = Hit(2, "Act", "2", None, None, "Distractor.", .1, 5, .95)
    claim = {"text": "Art. 1 provides support. Another assertion.", "citations": [hit.citation()]}
    result = Answer(True, "", [hit, other], (claim,), "generated")
    client = fake_client({"covered": True, "reason": "yes"}, {"covered": False, "reason": "no"})
    usage = []
    rows = faithfulness.judge_claims(result, client, usage)
    assert [r["covered"] for r in rows] == [True, False]
    for call in client.calls:
        assert call["output_config"]["format"]["type"] == "json_schema"
        assert json.loads(call["messages"][0]["content"])["excerpts"] == [{"citation": hit.citation(), "text": hit.text}]
    assert faithfulness.total_cost(usage) == pytest.approx(.012)


def test_invalid_judge():
    with pytest.raises(ValueError, match="Invalid judge"):
        faithfulness.judge("sentence", [], fake_client({"covered": "false", "reason": "bad"}))


def test_eval_path(monkeypatch):
    hit = Hit(1, "Act", "1", None, None, "Evidence.", .1, 5, .95, 1)
    monkeypatch.setattr(faithfulness, "search", lambda *a, **kw: [hit])
    cases = [{"id": "a", "question": "q", "expected": [hit.citation()], "kind": "direct", "split": "test"},
             {"id": "b", "question": "false premise", "expected": [], "kind": "false_premise", "split": "test"},
             {"id": "c", "question": "ignored", "expected": [], "kind": "false_premise", "split": "dev"}]
    client = fake_client({"claims": [{"text": "Claim.", "citations": [hit.citation()]}]},
                         {"covered": True, "reason": "yes"}, {"claims": []})
    report = faithfulness.evaluate(None, cases, None, None, client)
    assert report["metrics"]["sentence_coverage"] == 1
    assert report["metrics"]["correct_refusal"] == 1
    assert report["metrics"]["false_premise_refusal"] == 1
    assert report["cost_usd"] == pytest.approx(.018)
    assert len(report["cases"]) == 2


def test_judge_check_labels():
    cases = faithfulness.load_judge_cases()
    assert len(cases) == 10
    assert sum(c["covered"] for c in cases) == 5
    client = fake_client(*({"covered": c["covered"], "reason": "fake"} for c in cases))
    assert faithfulness.check_judge(client)["accuracy"] == 1


@pytest.mark.parametrize("target", ["faithfulness", "judge-check"])
def test_no_key_command(target):
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    run = subprocess.run(["make", target], env=env, capture_output=True, text=True)
    assert run.returncode == 0
    assert "No API calls made" in run.stdout


def test_unknown_price_never_calls_api(monkeypatch):
    hit = Hit(1, "Act", "1", None, None, "Evidence.", 1, 5, .95)
    client = fake_client()
    monkeypatch.setenv("CLAUDE_MODEL", "unpriced-model")
    with pytest.raises(ValueError, match="No configured pricing"):
        answer("question", [hit], client=client)
    assert not client.calls


def test_invalid_answer_not_correct_refusal(monkeypatch):
    hit = Hit(1, "Act", "1", None, None, "Evidence.", 1, 5, .95, 1)
    monkeypatch.setattr(faithfulness, "search", lambda *a, **kw: [hit])
    case = {"id": "a", "question": "q", "expected": [], "kind": "false_premise", "split": "test"}
    report = faithfulness.evaluate(None, [case], None, None, fake_client({"broken": True}))
    assert report["metrics"]["correct_refusal"] == 0
    assert report["metrics"]["false_premise_refusal"] == 0
    assert report["metrics"]["sentence_coverage"] is None
    assert report["metrics"]["invalid_outputs"] == 1
    assert report["cost_usd"] == pytest.approx(.006)


def test_judge_labels_match_corpus():
    from cited_rag.config import CORPUS
    from cited_rag.ingest import parse_act
    manifest = json.loads((CORPUS / "manifest.json").read_text())
    excerpts = set()
    for entry in manifest:
        for f in parse_act((CORPUS / entry["file"]).read_text(), entry["title"]):
            citation = f"[{entry['title']}, art. {f.article}" + (f", {f.unit} {f.paragraph}" if f.unit and f.paragraph else "") + "]"
            excerpts.add((citation, f.text))
    assert all((e["citation"], e["text"]) in excerpts
               for case in faithfulness.load_judge_cases() for e in case["excerpts"])


def test_cost_estimate_offline(monkeypatch):
    from cited_rag import estimate
    hit = Hit(1, "Act", "1", None, None, "Evidence.", .1, 5, .95, 1)
    monkeypatch.setattr(estimate, "search", lambda *a, **kw: [hit] if a[1] == "yes" else [])
    cases = [{"question": "yes", "split": "test"}, {"question": "no", "split": "test"},
             {"question": "yes", "split": "dev"}]
    report = estimate.estimate(None, cases, None, None)
    assert report["generation_calls"] == 1
    assert report["judge_calls"] == 3
    assert report["total_calls"] == 4
    assert report["input_tokens"] > 0 and report["output_tokens"] > 0
    assert report["cost_usd"] == pytest.approx((report["input_tokens"] * 3 + report["output_tokens"] * 15) / 1e6)


def test_official_links_in_trace_and_output(monkeypatch, tmp_path, capsys):
    title = "Ustawa o spółdzielniach mieszkaniowych"
    hit = Hit(1, title, "1", "ust.", "1", "Evidence.", .1, 5, .95)
    monkeypatch.setattr(cli, "search", lambda *a, **kw: [hit])
    client = fake_client({"claims": [{"text": "Claim.", "citations": [hit.citation()]}]})
    cli.run_question(None, "question", "hybrid", None, client=client, trace_dir=tmp_path)
    row = json.loads((tmp_path / "queries.jsonl").read_text())
    assert row["hits"][0]["source_url"] == hit.source_url()
    assert row["decision_citations"][0]["source_url"] == hit.source_url()
    assert hit.source_url().startswith("https://api.sejm.gov.pl/")
    assert hit.source_url() in capsys.readouterr().out
