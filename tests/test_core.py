import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from cited_rag.answer import answer
from cited_rag.cli import demo
from cited_rag.index import build_index, connect, ensure_index
from cited_rag.ingest import parse_act
from cited_rag.retrieve import Hit, rrf, search


class FakeEmbeddings:
    model_name = "synthetic-test-only"

    @staticmethod
    def feature(text):
        text = text.lower()
        features = np.array([any(t in text for t in words) for words in (
            ("celem", "potrzeb", "istnieje"), ("statut",), ("zebran",), ("temperatura", "słońca")
        )], dtype=np.float32)
        return features / max(1, np.linalg.norm(features))

    def passages(self, texts):
        return np.stack([self.feature(t) for t in texts])

    def query(self, text):
        return self.feature(text)


@pytest.fixture
def sample(tmp_path):
    text = """Art. 1. 1. Celem spółdzielni jest zaspokajanie potrzeb mieszkaniowych. Spółdzielnia mieszkaniowa istnieje w tym celu.
2. (uchylony)
Art. 2. § 1. Statut spółdzielni określa zasady.
§ 2. Termin zebrania każdego właściciela lokalu.
Art. 3[1]. Przepisy inne.
"""
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "sample.txt").write_text(text)
    (corpus / "manifest.json").write_text(json.dumps(
        [{"file": "sample.txt", "title": "Synthetic act"}]))
    db = tmp_path / "index.sqlite"
    model = FakeEmbeddings()
    build_index(db, corpus, model)
    with connect(db) as conn:
        yield conn, model, db, corpus


def test_parser():
    fragments = parse_act(
        "Art. 8[1]. 1. Treść.\n2a. (uchylony)\nArt. 10. § 1. Treść o art. 2 § 4.\n"
        "§ 2. Następna treść\nArt. 11–12. (pominięte)\nArt. 27[3a].11) Treść.", "Act")
    assert [(f.article, f.unit, f.paragraph, f.repealed) for f in fragments] == [
        ("8(1)", "ust.", "1", False), ("8(1)", "ust.", "2a", True),
        ("10", "§", "1", False), ("10", "§", "2", False), ("11–12", None, None, True), ("27(3a)", None, None, False)]
    assert "§ 4." in fragments[2].text


def test_rrf():
    scores = rrf([[1, 2], [2, 3]], k=10)
    assert scores[2] == pytest.approx(1 / 12 + 1 / 11)
    assert scores[2] > scores[1] > scores[3]


def test_modes(sample):
    conn, model, _, _ = sample
    for mode in ("bm25", "dense", "hybrid"):
        hits = search(conn, "statut", mode=mode, embedder=model)
        assert hits[0].citation() == "[Synthetic act, art. 2, § 1]"
        assert all("uchylony" not in hit.text for hit in hits)
        assert (hits[0].bm25 is None) == (mode == "dense")
        assert (hits[0].cosine is None) == (mode == "bm25")
    with pytest.raises(ValueError):
        search(conn, "statut", mode="invalid")


def test_retrieval_refusal(sample):
    conn, model, _, _ = sample
    hits = search(conn, "temperatura fotosfery Słońca", embedder=model)
    assert not answer("temperature", hits, retrieval_only=True).supported
    hits = search(conn, "statut", embedder=model)
    assert answer("statut", hits, retrieval_only=True).supported


def test_demo(sample, capsys, monkeypatch, tmp_path):
    monkeypatch.setattr("cited_rag.trace.TRACE_DIR", tmp_path / "traces")
    conn, model, _, _ = sample
    results = demo(conn, model)
    assert [r.supported for r in results] == [True, True, True, False]
    output = capsys.readouterr().out
    assert "[Synthetic act, art. 1, ust. 1]" in output
    assert "Brak podstawy" in output
    assert "rerank=" not in output
    assert "Order: reranker" not in output


def test_make_ask(sample, tmp_path):
    _, _, db, _ = sample
    root = Path(__file__).resolve().parents[1]
    venv = tmp_path / "venv"
    launcher = venv / "bin/python"
    launcher.parent.mkdir(parents=True)
    launcher.write_text(
        '#!/bin/sh\n'
        f'exec {shlex.quote(sys.executable)} {shlex.quote(str(tmp_path / "run_ask.py"))} "$@"\n'
    )
    launcher.chmod(0o755)
    (venv / ".setup-complete").touch()
    hf = tmp_path / "hf"
    hf.mkdir()
    (hf / ".cited-rag-models-ready").touch()
    (tmp_path / "run_ask.py").write_text('''
import os
import sys
from dataclasses import replace
from pathlib import Path

from cited_rag import cli, trace
from test_core import FakeEmbeddings

assert sys.argv[1:7] == ["-m", "cited_rag.cli", "ask", "--rerank", "--retrieval-only", "--"]
assert os.environ["HF_HUB_OFFLINE"] == os.environ["TRANSFORMERS_OFFLINE"] == "1"
assert "ANTHROPIC_API_KEY" not in os.environ
cli.E5 = FakeEmbeddings
def rerank(question, hits):
    score = 1.0 if question.startswith("Co opisuje") else -5.0
    return [replace(hit, cross_score=score) for hit in hits]

cli.CrossEncoderReranker = lambda: rerank
cli.ensure_index = lambda **kwargs: None
trace.TRACE_DIR = Path.cwd() / "traces"
sys.argv = sys.argv[2:]
raise SystemExit(cli.main())
''')
    env = {**os.environ, "HF_HOME": str(hf), "RAG_DB": str(db),
           "PYTHONPATH": os.pathsep.join((str(root), str(root / "tests"))),
           "ANTHROPIC_API_KEY": "synthetic-test-value"}
    make = ["make", "-f", str(root / "Makefile"), "ask", f"VENV={venv}"]

    question = 'Co opisuje "statut" spółdzielni? $10 $(literal)'
    cited = subprocess.run([*make, f"Q={question}"], cwd=tmp_path, env=env,
                           capture_output=True, text=True)
    assert cited.returncode == 0, cited.stderr
    assert f"Q: {question}\n" in cited.stdout
    assert "[Synthetic act, art. 2, § 1]" in cited.stdout
    assert "Jest podstawa" in cited.stdout
    assert "Order: reranker score (rerank=), highest first" in cited.stdout
    assert "; rerank=1.000" in cited.stdout

    refused = subprocess.run([*make, "Q=Jaka jest temperatura fotosfery Słońca?"],
                             cwd=tmp_path, env=env, capture_output=True, text=True, check=True)
    assert "Brak podstawy" in refused.stdout
    assert "routed: refused before retrieval" in refused.stdout

    weak = subprocess.run([*make, "Q=Czy statut opisuje remont dachu?"], cwd=tmp_path,
                          env=env, capture_output=True, text=True, check=True)
    assert "Brak podstawy" in weak.stdout
    assert "routed: refused" not in weak.stdout

    traces = list((tmp_path / "traces").iterdir())
    for bad_args in ([], ["Q= \t "]):
        invalid = subprocess.run([*make, *bad_args], cwd=tmp_path, env=env,
                                 capture_output=True, text=True)
        assert invalid.returncode != 0
        assert 'Usage: make ask Q="<question in Polish>"' in invalid.stderr
        assert "Traceback" not in invalid.stderr
    too_long = subprocess.run([*make, "Q=" + "a" * 1001], cwd=tmp_path, env=env,
                              capture_output=True, text=True)
    assert too_long.returncode != 0
    assert "Question too long" in too_long.stderr
    assert "Traceback" not in too_long.stderr
    assert list((tmp_path / "traces").iterdir()) == traces


def test_cache(sample):
    _, model, db, corpus = sample
    before = db.stat().st_mtime_ns
    ensure_index(db, corpus, model)
    assert db.stat().st_mtime_ns == before


def test_citation_and_llm_guard():
    hit = Hit(1, "Act", "8(1)", "ust.", "2", "Synthetic evidence.", 1, 5.0, .9)
    assert hit.citation() == "[Act, art. 8(1), ust. 2]"

    def client(payload):
        def create(**kwargs):
            assert hit.citation() in kwargs["messages"][0]["content"]
            assert "false premise" in kwargs["system"]
            return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(payload))])
        return SimpleNamespace(messages=SimpleNamespace(create=create))

    valid = {"claims": [{"text": "Synthetic claim.", "citations": [hit.citation()]}]}
    assert answer("question", [hit], client=client(valid)).supported
    invalid = {"claims": [{"text": "Unsupported claim.", "citations": ["[Other Act]"]}]}
    assert not answer("question", [hit], client=client(invalid)).supported
    assert not answer("false premise", [hit], client=client({"claims": []})).supported


def test_modes_different_rankings(sample):
    conn, model, _, _ = sample
    # The fake semantic encoder recognizes "potrzeb" as a feature even
    # when the exact token is absent from the lexical index.
    bm25 = search(conn, "statut potrzebny", mode="bm25", embedder=model)
    dense = search(conn, "statut potrzebny", mode="dense", embedder=model)
    assert bm25[0].fragment_id != dense[0].fragment_id


def test_search_passes_reranker(sample):
    conn, model, _, _ = sample
    normal = search(conn, "statut", embedder=model)
    reranked = search(conn, "statut", embedder=model, reranker=lambda q, hits: list(reversed(hits)))
    assert [h.fragment_id for h in reranked] == [h.fragment_id for h in reversed(normal)]


def test_inactive_reference(sample):
    from cited_rag.gate import inactive_reference
    conn, _, _, _ = sample
    # Synthetic index using a recognized act name. No real models involved.
    conn.execute("UPDATE fragments SET source='Ustawa o spółdzielniach mieszkaniowych'")
    question = "Co mówi art. 1 ust. 2 ustawy o spółdzielniach mieszkaniowych?"
    result = answer(question, [], retrieval_only=True, conn=conn)
    assert not result.supported
    assert "Przepis uchylony" in result.text
    assert "[Ustawa o spółdzielniach mieszkaniowych, art. 1, ust. 2]" in result.text
    assert inactive_reference(conn, "Co mówi art. 1 ustawy o spółdzielniach mieszkaniowych?") is None
    assert inactive_reference(conn, "Co mówi art. 1 ust. 2 ustawy o własności lokali?") is None
    conn.execute("UPDATE fragments SET repealed=1 WHERE article='3(1)'")
    assert inactive_reference(conn, "art. 3[1] ustawy o spółdzielniach mieszkaniowych") is not None


def test_inactive_range_and_all_units(sample):
    from cited_rag.gate import inactive_reference
    conn, _, _, _ = sample
    conn.execute("UPDATE fragments SET source='Prawo spółdzielcze'")
    conn.execute("UPDATE fragments SET repealed=1 WHERE article='2'")
    conn.execute("UPDATE fragments SET article='10–12', repealed=1 WHERE article='3(1)'")
    assert inactive_reference(conn, "Co mówi art. 2 Prawa spółdzielczego?") is not None
    assert inactive_reference(conn, "Prawo spółdzielcze, artykuł 2") is not None
    assert inactive_reference(conn, "Co mówi art. 11 Prawa spółdzielczego?").article == "10–12"
    assert inactive_reference(conn, "Co mówi art. 13 Prawa spółdzielczego?") is None


def test_variant_gates():
    from cited_rag.gate import accepts
    hit = Hit(1, "Act", "1", None, None, "text", .03, 20, .95, -5)
    assert accepts([hit], "hybrid")
    assert not accepts([hit], "hybrid+rerank")
    assert not accepts([], "bm25")


def test_footnote_inactive_index_and_stale_cache(sample):
    conn, model, db, corpus = sample
    conn.execute("UPDATE metadata SET value='3' WHERE key='schema'")
    conn.commit()
    ensure_index(db, corpus, model)
    with connect(db) as rebuilt:
        assert rebuilt.execute("SELECT value FROM metadata WHERE key='schema'").fetchone()[0] == "4"
    (corpus / "sample.txt").write_text(
        "Art. 1. 1. Celem spółdzielni jest zaspokajanie potrzeb.\n2. (utracił moc)8)\n")
    ensure_index(db, corpus, model)
    with connect(db) as fresh:
        row = fresh.execute("SELECT id, repealed, embedding FROM fragments WHERE paragraph='2'").fetchone()
        assert row["repealed"] == 1 and row["embedding"] is None
        assert fresh.execute("SELECT count(*) FROM lexical WHERE rowid=?", (row["id"],)).fetchone()[0] == 0
        assert all(h.paragraph != "2" for h in search(fresh, "utracił moc", embedder=model))


def test_benchmark_summary(capsys):
    from cited_rag.cli import print_benchmark
    from cited_rag.config import ROOT
    report = json.loads((ROOT / "results/ablation.json").read_text())
    print_benchmark("hybrid+rerank")
    metrics = report["metrics"]["hybrid+rerank"]
    expected = round(metrics["hit_at_5"] * metrics["in_scope"])
    assert f"Hit@5 {expected}/{metrics['in_scope']}" in capsys.readouterr().out
