"""Build a reproducible SQLite index from the bundled corpus."""
import hashlib
import json
import sqlite3
import time
from pathlib import Path

import numpy as np

from .config import CORPUS, DB_PATH
from .embeddings import E5
from .ingest import parse_act

INDEX_VERSION = "4"  # invalidate indexes built before footnote-aware parsing

SCHEMA = """
CREATE TABLE fragments (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,
    article TEXT NOT NULL,
    unit TEXT,
    paragraph TEXT,
    text TEXT NOT NULL,
    repealed INTEGER NOT NULL,
    embedding BLOB
);
CREATE VIRTUAL TABLE lexical USING fts5(text, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def connect(path=DB_PATH):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def fingerprint(corpus=CORPUS):
    manifest = (corpus / "manifest.json").read_bytes()
    digest = hashlib.sha256(manifest)
    for entry in json.loads(manifest):
        digest.update((corpus / entry["file"]).read_bytes())
    return digest.hexdigest()


def build_index(path=DB_PATH, corpus=CORPUS, embedder=None):
    start = time.monotonic()
    embedder = embedder or E5()
    manifest = json.loads((corpus / "manifest.json").read_text())
    fragments = []
    for act in manifest:
        fragments.extend(parse_act((corpus / act["file"]).read_text(), act["title"]))
    active = [f for f in fragments if not f.repealed]
    vectors = embedder.passages([f.text for f in active])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".building")
    temporary.unlink(missing_ok=True)
    try:
        with connect(temporary) as conn:
            conn.executescript(SCHEMA)
            embeddings = iter(vectors)
            for fid, f in enumerate(fragments, 1):
                vector = None if f.repealed else np.asarray(next(embeddings), dtype="<f4").tobytes()
                conn.execute("INSERT INTO fragments VALUES (?,?,?,?,?,?,?,?)",
                             (fid, f.source, f.article, f.unit, f.paragraph,
                              f.text, f.repealed, vector))
                if not f.repealed:
                    conn.execute("INSERT INTO lexical(rowid,text) VALUES (?,?)", (fid, f.text))
            conn.executemany("INSERT INTO metadata VALUES (?,?)",
                             [("model", embedder.model_name), ("corpus", fingerprint(corpus)),
                              ("schema", INDEX_VERSION)])
        conn.close()
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    elapsed = time.monotonic() - start
    print(f"Indexed {len(fragments)} fragments ({len(active)} searchable) in {elapsed:.2f}s")
    return len(fragments)


def ensure_index(path=DB_PATH, corpus=CORPUS, embedder=None):
    embedder = embedder or E5()
    if Path(path).exists():
        with connect(path) as conn:
            meta = dict(conn.execute("SELECT key,value FROM metadata"))
        conn.close()
        if meta == {"model": embedder.model_name, "corpus": fingerprint(corpus), "schema": INDEX_VERSION}:
            return
    build_index(path, corpus, embedder)
