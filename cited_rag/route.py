"""Rule-based routing before retrieval: questions on topics the system does not cover.

A question is refused only when it matches a topic rule AND mentions none of the
scope anchors (the words that tie a question to the bundled acts). That keeps
the router conservative: an in-scope question is never routed away because it
happens to contain a word such as "podatek" or "pozew".
"""
import json
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from .config import ROUTING_CONFIG


@dataclass(frozen=True)
class Route:
    routed: bool
    topic: str | None = None
    reason: str | None = None
    matched: str | None = None


@dataclass(frozen=True)
class Rules:
    anchors: tuple
    topics: tuple  # (topic id, reason, compiled patterns)
    prefix: str


def normalize(question):
    return unicodedata.normalize("NFC", question.replace("\xa0", " ")).casefold()


def load_rules(path=ROUTING_CONFIG):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("version") != 1:
        raise ValueError("Unsupported routing config version")
    compile_ = lambda patterns: tuple(re.compile(p, re.U) for p in patterns)
    topics = []
    for topic in data["topics"]:
        if not topic["patterns"] or not topic["reason"].strip():
            raise ValueError("Routing topic needs patterns and a reason: " + topic["id"])
        topics.append((topic["id"], topic["reason"], compile_(topic["patterns"])))
    ids = [t[0] for t in topics]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate routing topic id")
    return Rules(compile_(data["scope_anchors"]), tuple(topics), data["refusal_prefix"])


@lru_cache(maxsize=1)
def default_rules():
    return load_rules()


def route(question, rules=None):
    """Decide before any retrieval or model call; pure text rules, no I/O."""
    rules = rules or default_rules()
    text = normalize(question)
    if any(a.search(text) for a in rules.anchors):
        return Route(False)
    for topic, reason, patterns in rules.topics:
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                return Route(True, topic, f"{rules.prefix}: {reason}", match.group(0))
    return Route(False)
