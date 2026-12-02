"""Split consolidated legislation into article and subdivision fragments."""
import re
import unicodedata
from dataclasses import dataclass

# ELI type T PDFs use [n] for superscript insertions. Accept alternative forms.
NUM = r"\d+(?:[¹²³⁴⁵⁶⁷⁸⁹⁰]+|\(\d+[a-z]?\)|\[\d+[a-z]?\])?[a-z]?"
ART_RE = re.compile(rf"(?m)^\s*Art\.\s*({NUM}(?:[–-]{NUM})?)\s*\.")
UNIT_RE = re.compile(rf"(?m)^[ \t]*(?:(§)\s*)?({NUM})\.(?=\s|\d+\))")
# Footnote markers attached to article or subdivision headings.
FOOTNOTE = re.compile(r"^\s*\d+\)\s*")
# A trailing footnote number is not operative text. The bundled PDF also
# has one repeated marker followed by the footnote body (art. 48 ust. 3).
INACTIVE = re.compile(
    r"^\s*\((?:uchylon\w*|pominięt\w*|utracił[ao]? moc)\)[.;]?"
    r"(?:\s*(?P<note>\d+)\)(?:\s+(?P=note)\)\s+.*)?)?[.;]?\s*$", re.I)


@dataclass(frozen=True)
class Fragment:
    source: str
    article: str
    unit: str | None
    paragraph: str | None
    text: str
    repealed: bool


def clean(text: str) -> str:
    text = re.sub(r"(?<=[a-ząćęłńóśźż])-[ \t]*\n[ \t]*(?=[a-ząćęłńóśźż])", "", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_number(number: str) -> str:
    return number.replace("[", "(").replace("]", ")")


def chunks(text: str, limit: int = 1400):
    # Keep the same citation for every piece of a long subdivision.
    while len(text) > limit:
        end = text.rfind(" ", 0, limit)
        end = end if end > 0 else limit
        yield text[:end]
        text = text[end:].lstrip()
    if text:
        yield text


def parse_act(text: str, source: str) -> list[Fragment]:
    text = unicodedata.normalize("NFC", text.replace("\xa0", " "))
    matches = list(ART_RE.finditer(text))
    fragments = []
    for i, match in enumerate(matches):
        article = normalize_number(match[1])
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = FOOTNOTE.sub("", text[match.end():end], count=1).lstrip()
        # Paragraph references inside prose do not start a subdivision.
        units = list(UNIT_RE.finditer(block))
        spans = []
        if not units:
            spans.append((None, None, block))
        else:
            if block[:units[0].start()].strip():
                spans.append((None, None, block[:units[0].start()]))
            for j, unit in enumerate(units):
                stop = units[j + 1].start() if j + 1 < len(units) else len(block)
                spans.append(("§" if unit[1] else "ust.", normalize_number(unit[2]),
                              FOOTNOTE.sub("", block[unit.end():stop], count=1)))
        for unit, paragraph, body in spans:
            body = clean(body)
            for part in chunks(body):
                fragments.append(Fragment(source, article, unit, paragraph,
                                          part, bool(INACTIVE.fullmatch(body))))
    return fragments
