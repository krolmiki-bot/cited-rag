"""Stage D: questions on topics the system does not cover are refused before retrieval."""
import json

import pytest

from cited_rag import cli
from cited_rag.config import ROOT
from cited_rag.retrieve import Hit
from cited_rag.route import load_rules, route
from cited_rag.route_check import check, independent, load_routing


def boom(*args, **kwargs):
    raise AssertionError("must not be called for a routed question")


class ExplodingClient:
    messages = type("M", (), {"create": staticmethod(boom)})()


def trace_rows(directory):
    return [json.loads(line) for line in (directory / "queries.jsonl").read_text().splitlines()]


def test_route_refuses_without_retrieval_or_model(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "search", boom)
    monkeypatch.setattr("cited_rag.answer.request_json", boom)
    result = cli.run_question(None, "Jak obliczyć podatek dochodowy od umowy zlecenia?", "hybrid", None,
                              client=ExplodingClient(), trace_dir=tmp_path)
    assert not result.supported and result.reason == "routed" and result.hits == []
    out = capsys.readouterr().out
    assert "routed: refused before retrieval" in out
    assert "Brak podstawy w dostarczonych przepisach." in out


def test_route_reason_in_trace(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "search", boom)
    cli.run_question(None, "Jakie są objawy grypy i jak ją leczyć?", "hybrid", None, trace_dir=tmp_path)
    (row,) = trace_rows(tmp_path)
    assert row["decision"] == "refusal" and row["reason"] == "routed"
    assert row["route"]["topic"] == "medicine"
    assert row["route"]["reason"].startswith("Pytanie poza zakresem")
    assert row["hits"] == [] and row["usage"] == [] and row["cost_usd"] == 0


def test_route_in_scope_question_passes_on(monkeypatch, tmp_path):
    hit = Hit(1, "Synthetic act", "1", None, None, "Evidence.", .1, 5, .95)
    calls = []
    monkeypatch.setattr(cli, "search", lambda *a, **kw: calls.append(a) or [hit])
    result = cli.run_question(None, "Co powinien określać statut spółdzielni?", "hybrid", None,
                              retrieval_only=True, trace_dir=tmp_path)
    assert calls and result.supported
    assert "route" not in trace_rows(tmp_path)[0]


def test_route_scope_anchor_keeps_in_scope_question():
    # Topic words inside a question that names the covered acts are not routed away.
    assert not route("Czy spółdzielnia płaci podatek od nieruchomości?").routed
    assert not route("Czy właściciel lokalu może wnieść pozew o uchylenie uchwały?").routed
    assert route("Czy mogę wnieść pozew w mojej sprawie?").routed


def test_route_rules_file_is_valid_and_covers_topics():
    rules = load_rules()
    assert len(rules.topics) >= 8 and rules.anchors
    assert all(reason and patterns for _, reason, patterns in rules.topics)
    assert route("").routed is False


def test_route_rules_reject_bad_config(tmp_path):
    bad = tmp_path / "r.json"
    bad.write_text(json.dumps({"version": 1, "refusal_prefix": "x", "scope_anchors": [],
                               "topics": [{"id": "a", "reason": "r", "patterns": ["x"]},
                                          {"id": "a", "reason": "r", "patterns": ["y"]}]}))
    with pytest.raises(ValueError):
        load_rules(bad)
    bad.write_text(json.dumps({"version": 2}))
    with pytest.raises(ValueError):
        load_rules(bad)


def test_route_dev_set_shape_is_independent_of_cases():
    rows = load_routing()
    dev = [r for r in rows if r["split"] == "dev"]
    assert len(dev) >= 20
    assert sum(r["route"] for r in dev) == len(dev) - sum(r["route"] for r in dev)
    cases = {json.loads(l)["question"] for l in (ROOT / "evals/cases.jsonl").read_text().splitlines() if l.strip()}
    assert not cases & {r["question"] for r in rows}
    assert len({r["id"] for r in rows}) == len(rows)


def test_route_check_never_routes_in_scope_cases_away():
    from cited_rag.evaluate import load_cases
    result = check(load_routing(), load_cases())
    assert result["in_scope_total"] >= 60
    assert result["in_scope_away"] == []
    assert result["dev_total"] >= 20


def synthetic_set(tmp_path):
    rows = [
        {"id": "S-1", "question": "Jakie są objawy grypy i jak ją leczyć?", "expected": "out_of_scope", "kind": "t"},
        {"id": "S-2", "question": "Jak obliczyć podatek dochodowy od umowy zlecenia?", "expected": "out_of_scope", "kind": "t"},
        {"id": "S-3", "question": "Zażółć gęślą jaźń bez żadnego tematu?", "expected": "out_of_scope", "kind": "t"},
        {"id": "S-4", "question": "Co powinien określać statut spółdzielni?", "expected": "in_scope", "kind": "t"},
        {"id": "S-5", "question": "Czy mogę wnieść pozew w mojej sprawie?", "expected": "in_scope", "kind": "t"},
    ]
    dataset = tmp_path / "set.jsonl"
    dataset.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return dataset, tmp_path / "set.sha256", tmp_path / "out" / "result.json"


def write_manifest(dataset, manifest):
    import hashlib
    manifest.write_text(hashlib.sha256(dataset.read_bytes()).hexdigest() + "  evals/routing_independent.jsonl\n")


def test_route_independent_not_present(tmp_path, capsys):
    code = independent(tmp_path / "none.jsonl", tmp_path / "none.sha256", tmp_path / "r.json")
    assert code == 0
    assert capsys.readouterr().out.strip() == "routing independent: not present"
    assert not (tmp_path / "r.json").exists()


def test_route_independent_hash_mismatch_measures_nothing(tmp_path, capsys):
    dataset, manifest, results = synthetic_set(tmp_path)
    assert independent(dataset, manifest, results) == 1  # no manifest at all
    manifest.write_text("0" * 64 + "  evals/routing_independent.jsonl\n")
    assert independent(dataset, manifest, results) == 1  # wrong hash
    out = capsys.readouterr().out.strip().splitlines()
    assert out == ["routing independent: hash mismatch, not measured"] * 2
    assert not results.exists()


def test_route_independent_counts_on_hand_example(tmp_path, capsys):
    dataset, manifest, results = synthetic_set(tmp_path)
    write_manifest(dataset, manifest)
    assert independent(dataset, manifest, results) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert out == ["routing independent out_of_scope refused before retrieval: 2/3",
                   "routing independent in_scope wrongly refused: 1/2"]
    data = json.loads(results.read_text())
    assert (data["out_of_scope_refused"], data["out_of_scope_total"]) == (2, 3)
    assert (data["in_scope_wrongly_refused"], data["in_scope_total"]) == (1, 2)
    assert data["out_of_scope_not_refused_ids"] == ["S-3"]
    assert data["in_scope_wrongly_refused_ids"] == ["S-5"]


def test_route_independent_can_report_without_writing(tmp_path, capsys):
    dataset, manifest, results = synthetic_set(tmp_path)
    write_manifest(dataset, manifest)
    results.parent.mkdir()
    results.write_text("existing report")

    assert independent(dataset, manifest, results, write_results=False) == 0
    assert "wrongly refused: 1/2" in capsys.readouterr().out
    assert results.read_text() == "existing report"


def test_route_independent_results_are_deterministic_and_clean(tmp_path):
    dataset, manifest, results = synthetic_set(tmp_path)
    write_manifest(dataset, manifest)
    independent(dataset, manifest, results)
    first = results.read_bytes()
    results.unlink()
    independent(dataset, manifest, results)
    assert results.read_bytes() == first
    text = first.decode()
    assert str(tmp_path) not in text and "/home/" not in text


def test_route_independent_rejects_malformed_set(tmp_path, capsys):
    dataset, manifest, results = synthetic_set(tmp_path)
    dataset.write_text('{"id": "X", "question": "q", "expected": "maybe"}\n')
    write_manifest(dataset, manifest)
    assert independent(dataset, manifest, results) == 1
    assert "not measured" in capsys.readouterr().out
    assert not results.exists()
