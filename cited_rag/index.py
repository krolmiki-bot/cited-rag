"""Build a reproducible SQLite index from the bundled corpus."""
import hashlib
import json
import sqlite3
import time
from contextlib import closing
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


def fragment_key(f):
    """Identity of an embedded fragment: the embedding depends on text, the key adds its citation."""
    return (f.source, f.article, f.unit, f.paragraph, f.text)


def previous_embeddings(path, embedder):
    """Stored vectors of a compatible existing index, keyed by fragment identity (else empty)."""
    if not Path(path).exists():
        return {}
    try:
        with closing(connect(path)) as conn:
            meta = dict(conn.execute("SELECT key,value FROM metadata"))
            if meta.get("model") != embedder.model_name or meta.get("schema") != INDEX_VERSION:
                return {}
            rows = conn.execute("SELECT source,article,unit,paragraph,text,embedding FROM fragments "
                                "WHERE repealed=0 AND embedding IS NOT NULL").fetchall()
    except sqlite3.Error:
        return {}
    return {tuple(r[:5]): bytes(r[5]) for r in rows}


def write_index(path, corpus, embedder, previous):
    """Write the whole index file; embed only fragments missing from `previous`."""
    manifest = json.loads((corpus / "manifest.json").read_text())
    fragments = []
    for act in manifest:
        fragments.extend(parse_act((corpus / act["file"]).read_text(), act["title"]))
    active = [f for f in fragments if not f.repealed]
    blobs = [previous.get(fragment_key(f)) for f in active]
    missing = [i for i, blob in enumerate(blobs) if blob is None]
    if missing:
        fresh = embedder.passages([active[i].text for i in missing])
        for i, vector in zip(missing, fresh):
            blobs[i] = np.asarray(vector, dtype="<f4").tobytes()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".building")
    temporary.unlink(missing_ok=True)
    try:
        with connect(temporary) as conn:
            conn.executescript(SCHEMA)
            stored = iter(blobs)
            for fid, f in enumerate(fragments, 1):
                vector = None if f.repealed else next(stored)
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
    return len(fragments), len(active), len(missing), len(active) - len(missing)


def build_index(path=DB_PATH, corpus=CORPUS, embedder=None):
    start = time.monotonic()
    total, searchable, _, _ = write_index(path, corpus, embedder or E5(), {})
    elapsed = time.monotonic() - start
    print(f"Indexed {total} fragments ({searchable} searchable) in {elapsed:.2f}s")
    return total


def update_index(path=DB_PATH, corpus=CORPUS, embedder=None):
    """Rebuild the index file from the manifest, re-embedding only new or changed fragments.

    Acts removed from the manifest disappear; a different model or schema re-embeds everything.
    """
    start = time.monotonic()
    embedder = embedder or E5()
    total, searchable, embedded, reused = write_index(
        path, corpus, embedder, previous_embeddings(path, embedder))
    print(f"index: embedded {embedded} fragments, reused {reused} fragments "
          f"({total} total, {searchable} searchable, {time.monotonic() - start:.2f}s)")
    return embedded, reused


def ensure_index(path=DB_PATH, corpus=CORPUS, embedder=None):
    embedder = embedder or E5()
    if Path(path).exists():
        with connect(path) as conn:
            meta = dict(conn.execute("SELECT key,value FROM metadata"))
        conn.close()
        if meta == {"model": embedder.model_name, "corpus": fingerprint(corpus), "schema": INDEX_VERSION}:
            return
    build_index(path, corpus, embedder)
