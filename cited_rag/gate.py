"""Evidence gating independent of retrieval ranking."""
import re

from .config import REFUSAL_GATES
from .ingest import NUM, normalize_number
from .retrieve import Hit

ACT_NAMES = {
    "Ustawa o spółdzielniach mieszkaniowych": r"ustaw(?:a|y|ie|ę|ą) o spółdzielniach mieszkaniowych",
    "Prawo spółdzielcze": r"praw(?:o spółdzielcze|a spółdzielczego|ie spółdzielczym|em spółdzielczym)",
    "Ustawa o własności lokali": r"ustaw(?:a|y|ie|ę|ą) o własności lokali",
}


def inactive_reference(conn, question):
    """Return a cited inactive article/subdivision only for explicit references."""
    if conn is None:
        return None
    ref = rf"\b(?:art\.|artykuł(?:u|em|owi)?)\s*({NUM})(?![\w(\[])\s*(?:(ust\.|§)\s*({NUM})\s*)?"
    for source, name in ACT_NAMES.items():
        patterns = (rf"{ref},?\s*(?:{name})\b",
                    rf"\b(?:{name})\s*[,:(]?\s*{ref}")
        matches = (m for pattern in patterns for m in re.finditer(pattern, question, re.I))
        for match in matches:
            article, unit, paragraph = match.groups()
            article = normalize_number(article)
            rows = conn.execute("SELECT * FROM fragments WHERE source=? ORDER BY id", (source,)).fetchall()
            candidates = []
            for row in rows:
                number = row["article"]
                same = number == article
                if not same and article.isdecimal():
                    bounds = re.fullmatch(r"(\d+)[–-](\d+)", number)
                    same = bool(bounds and int(bounds[1]) <= int(article) <= int(bounds[2]))
                if same:
                    candidates.append(row)
            if not candidates:
                continue
            if not all(r["repealed"] for r in candidates) and unit:
                candidates = [r for r in candidates if r["unit"] == unit.lower() and
                              r["paragraph"] == normalize_number(paragraph)]
            if candidates and all(r["repealed"] for r in candidates):
                r = candidates[0]
                return Hit(r["id"], r["source"], r["article"], r["unit"],
                           r["paragraph"], r["text"], 0)
    return None


def features(hits):
    return {field: max((getattr(h, field) for h in hits if getattr(h, field) is not None),
                       default=None) for field in ("bm25", "cosine", "cross_score")}


def passes(scores, rule):
    checks = [scores[field] is not None and scores[field] >= cutoff
              for field, cutoff in rule["thresholds"].items()]
    return all(checks) if rule["operator"] == "and" else any(checks)


def old_passes(hits):
    return passes(features(hits), {"operator": "or", "thresholds": {"bm25": 2.0, "cosine": .82}})


def accepts(hits, variant):
    return passes(features(hits), REFUSAL_GATES[variant])
