import hashlib
import json
import re

import pytest

from cited_rag import fetch_isap
from cited_rag.config import ROOT


def test_add_act_offline(tmp_path, monkeypatch):
    out = tmp_path / "corpus"
    out.mkdir()
    existing = [{"file": "old.txt", "title": "Old act", "original": "DU/2000/1"}]
    (out / "manifest.json").write_text(json.dumps(existing))
    (out / "old.txt").write_text("Original")
    monkeypatch.setattr(fetch_isap, "latest_consolidated", lambda address: "DU/2025/1")
    monkeypatch.setattr(fetch_isap, "get", lambda url: (
        json.dumps({"texts": [{"type": "T", "fileName": "test.pdf"}]}).encode()
        if url.endswith("/2025/1") else b"fake PDF"))
    monkeypatch.setattr(fetch_isap, "pdf_to_text", lambda raw: "Art. 1. Synthetic text.\n")
    fetch_isap.main(["--out", str(out), "--add", "DU/2001/2", "new", "New act"])
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest[:-1] == existing
    assert (out / "old.txt").read_text() == "Original"
    entry = manifest[-1]
    assert entry["file"] == "new.txt"
    assert entry["original"] == "DU/2001/2"
    assert entry["sha256"] == hashlib.sha256((out / "new.txt").read_bytes()).hexdigest()
    with pytest.raises(ValueError):
        fetch_isap.add_act(out, "DU/2001/2", "new", "New act")
    with pytest.raises(ValueError):
        fetch_isap.add_act(out, "DU/2001/3", "../escape", "Other")
    assert json.loads((out / "manifest.json").read_text()) == manifest


def test_skill_references():
    targets = set(re.findall(r"(?m)^([\w-]+):", (ROOT / "Makefile").read_text()))
    skills = list((ROOT / ".agents/skills").glob("*/SKILL.md"))
    assert len(skills) >= 2
    for skill in skills:
        body = skill.read_text()
        for target in re.findall(r"\bmake ([\w-]+)", body):
            assert target in targets, (skill.name, target)
        for path in re.findall(r"\x60((?:[.\w-]+/)*[\w.-]+\.(?:md|py|json|jsonl|txt))\x60", body):
            assert (ROOT / path).is_file(), (skill.name, path)
        for module in re.findall(r"\bpython -m ([\w.]+)", body):
            assert (ROOT / (module.replace(".", "/") + ".py")).is_file(), (skill.name, module)
        for directory in re.findall(r"`([.\w/-]+/)`", body):
            assert (ROOT / directory).is_dir(), (skill.name, directory)
        link = ROOT / ".claude/skills" / skill.parent.name
        assert link.is_symlink() and not link.readlink().is_absolute()
        assert link.resolve() == skill.parent.resolve()
