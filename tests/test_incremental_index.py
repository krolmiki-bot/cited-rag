"""Stage D: adding an act re-embeds only its fragments."""
import json

import numpy as np
import pytest

from cited_rag import cli
from cited_rag.config import CORPUS
from cited_rag.index import build_index, connect, update_index


class CountingEmbedder:
    model_name = "synthetic-counting"

    def __init__(self):
        self.texts = []

    def passages(self, texts):
        self.texts.extend(texts)
        return np.stack([np.full(4, len(t) % 7 + 1, dtype=np.float32) / 8 for t in texts]) if texts else np.empty((0, 4))

    def query(self, text):
        return np.ones(4, dtype=np.float32)


ACT_A = "Art. 1. 1. Pierwsza treść aktu A.\n2. (uchylony)\nArt. 2. § 1. Druga treść aktu A.\n"
ACT_B = "Art. 1. 1. Pierwsza treść aktu B.\nArt. 2. 1. Kolejna treść aktu B.\n"


@pytest.fixture
def corpus(tmp_path):
    directory = tmp_path / "corpus"
    directory.mkdir()
    (directory / "a.txt").write_text(ACT_A)
    (directory / "b.txt").write_text(ACT_B)
    return directory


def manifest(corpus, *names):
    (corpus / "manifest.json").write_text(json.dumps([{"file": f"{n}.txt", "title": f"Act {n.upper()}"} for n in names]))


def rows(db):
    with connect(db) as conn:
        return [tuple(r) for r in conn.execute("SELECT * FROM fragments ORDER BY id")]


def test_index_incremental_first_run_embeds_all(corpus, tmp_path, capsys):
    manifest(corpus, "a")
    embedder = CountingEmbedder()
    assert update_index(tmp_path / "i.sqlite", corpus, embedder) == (2, 0)
    assert "index: embedded 2 fragments, reused 0 fragments" in capsys.readouterr().out


def test_index_incremental_unchanged_run_embeds_nothing(corpus, tmp_path):
    manifest(corpus, "a")
    db, embedder = tmp_path / "i.sqlite", CountingEmbedder()
    update_index(db, corpus, embedder)
    embedder.texts.clear()
    assert update_index(db, corpus, embedder) == (0, 2)
    assert embedder.texts == []


def test_index_incremental_added_act_embeds_only_its_fragments(corpus, tmp_path):
    manifest(corpus, "a")
    db, embedder = tmp_path / "i.sqlite", CountingEmbedder()
    update_index(db, corpus, embedder)
    embedder.texts.clear()
    manifest(corpus, "a", "b")
    assert update_index(db, corpus, embedder) == (2, 2)
    assert sorted(embedder.texts) == sorted(["Pierwsza treść aktu B.", "Kolejna treść aktu B."])


def test_index_incremental_equals_full_build(corpus, tmp_path):
    manifest(corpus, "a")
    db = tmp_path / "inc.sqlite"
    update_index(db, corpus, CountingEmbedder())
    manifest(corpus, "a", "b")
    update_index(db, corpus, CountingEmbedder())
    build_index(tmp_path / "full.sqlite", corpus, CountingEmbedder())
    assert rows(db) == rows(tmp_path / "full.sqlite")


def test_index_incremental_removed_act_disappears(corpus, tmp_path):
    manifest(corpus, "a", "b")
    db = tmp_path / "i.sqlite"
    update_index(db, corpus, CountingEmbedder())
    manifest(corpus, "b")
    assert update_index(db, corpus, CountingEmbedder()) == (0, 2)
    assert {r[1] for r in rows(db)} == {"Act B"}
    with connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM lexical").fetchone()[0] == 2


def test_index_incremental_changed_text_and_other_model_reembed(corpus, tmp_path):
    manifest(corpus, "a")
    db = tmp_path / "i.sqlite"
    update_index(db, corpus, CountingEmbedder())
    (corpus / "a.txt").write_text(ACT_A.replace("Druga treść", "Zmieniona treść"))
    assert update_index(db, corpus, CountingEmbedder()) == (1, 1)
    other = CountingEmbedder()
    other.model_name = "another-model"
    assert update_index(db, corpus, other) == (2, 0)


def test_index_incremental_ignores_corrupt_index_file(corpus, tmp_path):
    manifest(corpus, "a")
    db = tmp_path / "i.sqlite"
    db.write_bytes(b"not a database")
    assert update_index(db, corpus, CountingEmbedder()) == (2, 0)


def test_index_cli_corpus_and_db_options(corpus, tmp_path, monkeypatch, capsys):
    manifest(corpus, "a")
    monkeypatch.setattr(cli, "E5", CountingEmbedder)
    monkeypatch.setattr("sys.argv", ["cited_rag", "index", "--corpus", str(corpus), "--db", str(tmp_path / "x.sqlite")])
    cli.main()
    assert "index: embedded 2 fragments, reused 0 fragments" in capsys.readouterr().out
    assert (tmp_path / "x.sqlite").exists()


def test_index_bundled_corpus_manifest_is_complete():
    names = {e["file"] for e in json.loads((CORPUS / "manifest.json").read_text())}
    assert names == {p.name for p in CORPUS.glob("*.txt")}
