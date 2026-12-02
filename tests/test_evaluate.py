from collections import Counter, defaultdict
import json
import hashlib
import re


from cited_rag.config import CORPUS, RERANK_CANDIDATES
from cited_rag.evaluate import load_cases, hit_at_k, reciprocal_rank, summarize
from cited_rag.ingest import ART_RE, parse_act
from cited_rag.retrieve import Hit
from cited_rag.rerank import CrossEncoderReranker


def test_metrics():
    assert hit_at_k(["b"], ["a", "b"], 1) == 0
    assert hit_at_k(["b", "c"], ["a", "b"], 2) == 1
    assert reciprocal_rank(["b"], ["a", "b"]) == 0.5
    assert reciprocal_rank(["c"], ["a", "b"]) == 0
    rows = [
        dict(expected=["b"], ranked=["a", "b"], refused=False, seconds=1),
        dict(expected=["c"], ranked=["a"], refused=True, seconds=2),
        dict(expected=[], ranked=["a"], refused=True, seconds=3),
    ]
    m = summarize(rows)
    assert m["hit_at_5"] == .5
    assert m["mrr_at_10"] == .25
    assert m["correct_refusal"] == 1
    assert m["false_refusal"] == .5
    assert m["seconds_per_question"] == 2


def fourgrams(text):
    words = re.findall(r"[^\W_]+", text.casefold())
    return set(zip(words, words[1:], words[2:], words[3:]))


def test_corpus_and_cases():
    active = defaultdict(list)
    expected_counts = {"housing.txt": 86, "cooperative.txt": 249, "ownership.txt": 40}
    manifest = json.loads((CORPUS / "manifest.json").read_text())
    assert set(expected_counts) <= {act["file"] for act in manifest}
    for act in manifest:
        text = (CORPUS / act["file"]).read_text()
        fragments = parse_act(text, act["title"])
        assert fragments, act["file"]
        assert hashlib.sha256(text.encode()).hexdigest() == act["sha256"]
        if act["file"] in expected_counts:
            assert len(ART_RE.findall(text)) == expected_counts[act["file"]]
            assert len({f.article for f in fragments}) == expected_counts[act["file"]]
        for f in fragments:
            if not f.repealed:
                hit = Hit(0, f.source, f.article, f.unit, f.paragraph, f.text, 0)
                active[hit.citation()].append(f.text)
    cases = load_cases()
    assert len(cases) >= 60
    assert len({c["id"] for c in cases}) == len(cases)
    assert len({c["question"] for c in cases}) == len(cases)
    kinds = Counter(c["kind"] for c in cases)
    assert set(kinds) == {"direct", "paraphrase", "out_of_scope", "false_premise", "repealed"}
    assert all(kinds[k] >= 2 for k in ("out_of_scope", "false_premise", "repealed"))
    negatives = [c for c in cases if not c["expected"]]
    assert len(negatives) >= 10
    assert kinds["paraphrase"] >= (len(cases) - len(negatives)) / 2
    splits = Counter(c["split"] for c in cases)
    assert set(splits) == {"dev", "test"}
    assert splits["test"] == 40
    assert splits["dev"] >= 45
    sources = set()
    for c in cases:
        assert set(c) == {"id", "question", "expected", "kind", "split", "note"}
        assert c["note"] and c["question"]
        assert bool(c["expected"]) == (c["kind"] in ("direct", "paraphrase"))
        for citation in c["expected"]:
            assert citation in active
            sources.add(citation.split(", art.")[0])
            if c["kind"] == "paraphrase":
                for text in active[citation]:
                    assert not fourgrams(c["question"]) & fourgrams(text), c["id"]
    assert len(sources) == 3


def test_reranker_fake():
    class FakeModel:
        def predict(self, pairs, **kwargs):
            assert pairs == [("question", "first"), ("question", "second")]
            return [0.1, 0.9]

    a = Hit(1, "Act", "1", None, None, "first", 0.03, 4, .8)
    b = Hit(2, "Act", "2", None, None, "second", 0.02, 1, .7)
    result = CrossEncoderReranker(FakeModel())("question", [a, b])
    assert [h.fragment_id for h in result] == [2, 1]
    assert [h.cross_score for h in result] == [0.9, 0.1]
    assert result[0].bm25 == b.bm25


def test_reranker_limits_candidates_and_keeps_ties_stable():
    class FakeModel:
        def predict(self, pairs, **kwargs):
            assert len(pairs) == RERANK_CANDIDATES
            return [0] * len(pairs)

    hits = [Hit(i, "Act", str(i), None, None, str(i), 0)
            for i in range(RERANK_CANDIDATES + 2)]
    result = CrossEncoderReranker(FakeModel())("question", hits)
    assert [h.fragment_id for h in result] == [h.fragment_id for h in hits]
    assert all(h.cross_score == 0 for h in result[:RERANK_CANDIDATES])
    assert all(h.cross_score is None for h in result[RERANK_CANDIDATES:])


def test_failures_reports_wrong_gate_and_missing_citation():
    from cited_rag.evaluate import failures
    rows = [
        dict(id="miss", question="positive", expected=["expected"], ranked=["other"], refused=False),
        dict(id="false-accept", question="negative", expected=[], ranked=["other"], refused=False),
        dict(id="ok", question="positive", expected=["expected"], ranked=["expected"], refused=False),
    ]
    result = failures("hybrid", rows)
    assert "miss — Hit@5 miss" in result
    assert "false-accept — wrong refusal decision" in result
    assert "Top five: other" in result
    assert "## ok" not in result

def test_frozen_test_split():
    from cited_rag.config import ROOT
    lines = (ROOT / "evals/cases.jsonl").read_bytes().splitlines(keepends=True)
    frozen = b"".join(line for line in lines if json.loads(line)["split"] == "test")
    assert hashlib.sha256(frozen).hexdigest() == "ea9043a3b39d5f99cfcb2e04c7a1ecafe76d9a0d1327581a964546e07fef7d22"


def test_calibration_respects_false_refusal_limit():
    from cited_rag.calibrate import fit
    from cited_rag.gate import passes
    rows = [dict(expected=["c"], scores={"bm25": i}, inactive=False) for i in range(10)]
    rows += [dict(expected=[], scores={"bm25": i}, inactive=False) for i in (-3, -2, 0)]
    rule = fit(rows, "bm25")
    assert sum(not passes(r["scores"], rule) for r in rows[:10]) == 1
    assert all(not passes(r["scores"], rule) for r in rows[10:])


def test_inactive_footnote_markers():
    text = """Art. 1. (uchylony)5)
Art. 2. 1. (utracił moc)8)
2. (pominięty) 9).
3. Obowiązuje (uchylony)5) tylko w części.
Art. 3. (utracił moc)17) 17) Z dniem wskazanym w przypisie.
Art. 4. (uchylony)5) Tekst, który nie jest przypisem.
"""
    fragments = parse_act(text, "Act")
    assert [f.repealed for f in fragments] == [True, True, True, False, True, False]


def test_inactive_corpus_footnotes():
    corrected = {("9(2)", "2"), ("9(2)", "3"), ("12", "1(1)"), ("17(2)", "2"),
                 ("27(2)", None), ("35", "2(1)"), ("35", "4(1)"), ("44", "1"),
                 ("44", "2"), ("48", "3")}
    counts = {"housing.txt": 48, "cooperative.txt": 80, "ownership.txt": 5}
    for entry in json.loads((CORPUS / "manifest.json").read_text()):
        fragments = parse_act((CORPUS / entry["file"]).read_text(), entry["title"])
        inactive = {(f.article, f.paragraph) for f in fragments if f.repealed}
        if entry["file"] in counts:
            assert sum(f.repealed for f in fragments) == counts[entry["file"]]
        assert all(f.repealed for f in fragments if re.match(r"^\((?:uchylon|pominięt|utracił)", f.text, re.I))
        if entry["file"] == "housing.txt":
            assert corrected <= inactive
