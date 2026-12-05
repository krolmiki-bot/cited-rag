"""Funnel measurement on a synthetic set with injected route/search/answer: no index, no models."""
import hashlib
import json
from types import SimpleNamespace

from cited_rag.funnel import funnel, load_verified, measure_funnel
from cited_rag.route import Route

ROWS = [
    ("F-1", "routed out", "out_of_scope"),
    ("F-2", "gate out", "out_of_scope"),
    ("F-3", "accepted out", "out_of_scope"),
    ("F-4", "gate out two", "out_of_scope"),
    ("F-5", "accepted in", "in_scope"),
    ("F-6", "routed in", "in_scope"),
    ("F-7", "gate in", "in_scope"),
]


def fake_route(question):
    return Route(question.startswith("routed"))


def fake_search(question):
    return [question]


def fake_answer(question, hits):
    assert hits == [question]
    return SimpleNamespace(supported=question.startswith("accepted"))


def write_set(tmp_path, good_hash=True):
    dataset = tmp_path / "set.jsonl"
    dataset.write_text("".join(json.dumps({"id": i, "question": q, "expected": e, "kind": "t"}) + "\n"
                               for i, q, e in ROWS), encoding="utf-8")
    manifest = tmp_path / "set.sha256"
    digest = hashlib.sha256(dataset.read_bytes()).hexdigest() if good_hash else "0" * 64
    manifest.write_text(digest + "  evals/routing_independent.jsonl\n")
    return dataset, manifest, tmp_path / "out" / "funnel.json"


def test_funnel_counts_routing_gate_and_in_scope_refusals(tmp_path, capsys):
    dataset, manifest, results = write_set(tmp_path)
    assert funnel(fake_search, fake_answer, fake_route, dataset, manifest, results) == 0
    assert capsys.readouterr().out.splitlines() == [
        "routing funnel out_of_scope refused by routing: 1/4",
        "routing funnel out_of_scope refused by routing or evidence gate: 3/4",
        "routing funnel in_scope refused by routing or evidence gate: 2/3"]
    m = json.loads(results.read_text())
    assert m["out_of_scope_refused_by_routing_ids"] == ["F-1"]
    assert m["out_of_scope_refused_by_evidence_gate_ids"] == ["F-2", "F-4"]
    assert m["out_of_scope_not_refused_ids"] == ["F-3"]
    assert m["in_scope_refused_ids"] == ["F-6", "F-7"] and m["in_scope_accepted_ids"] == ["F-5"]


def test_funnel_does_not_search_routed_questions():
    def search(question):
        assert not question.startswith("routed")
        return [question]
    rows = [{"id": i, "question": q, "expected": e} for i, q, e in ROWS]
    assert measure_funnel(rows, search, fake_answer, fake_route)["out_of_scope_total"] == 4


def test_funnel_hash_mismatch_measures_nothing(tmp_path, capsys):
    dataset, manifest, results = write_set(tmp_path, good_hash=False)
    called = []
    code = funnel(lambda q: called.append(q), fake_answer, fake_route, dataset, manifest, results)
    assert code == 1 and not called and not results.exists()
    assert capsys.readouterr().out.strip() == "routing funnel: hash mismatch, not measured"
    manifest.unlink()
    assert load_verified(dataset, manifest) is None


def test_funnel_results_file_is_deterministic(tmp_path):
    dataset, manifest, results = write_set(tmp_path)
    funnel(fake_search, fake_answer, fake_route, dataset, manifest, results)
    first = results.read_bytes()
    funnel(fake_search, fake_answer, fake_route, dataset, manifest, results)
    assert results.read_bytes() == first
    text = first.decode()
    assert "/home" not in text and "seconds" not in text
