"""Fetch official consolidated snapshots from the Sejm ELI API.

Use type T PDFs, which preserve inserted article numbers as bracket notation.
Requires Poppler's pdftotext only when refreshing the bundled corpus.
"""
import argparse
import hashlib
import json
import re
import subprocess
import unicodedata
from datetime import date
from pathlib import Path

from .config import CORPUS

API = "https://api.sejm.gov.pl/eli/acts"
ACTS = {
    "housing": ("DU/2001/27", "Ustawa o spółdzielniach mieszkaniowych"),
    "cooperative": ("DU/1982/210", "Prawo spółdzielcze"),
    "ownership": ("DU/1994/388", "Ustawa o własności lokali"),
}


def get(url: str) -> bytes:
    return subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                           "--max-time", "60", url], capture_output=True, check=True).stdout


def latest_consolidated(address: str) -> str:
    refs = json.loads(get(f"{API}/{address}/references"))
    candidates = [item["act"] for item in refs["Inf. o tekście jednolitym"]
                  if item["act"]["status"] == "obowiązujący"]
    return max(candidates, key=lambda item: item["promulgation"])["ELI"]


def pdf_to_text(data: bytes) -> str:
    raw = subprocess.run(["pdftotext", "-layout", "-", "-"], input=data,
                         capture_output=True, check=True).stdout.decode("utf-8")
    raw = unicodedata.normalize("NFC", raw)
    # Exclude the notice (including signatures and quoted amendment provisions).
    pages = raw.split("\f")
    start = next(i for i, page in enumerate(pages)
                 if re.search(r"Załącznik do obwieszczenia", page))
    body = []
    for page in pages[start:]:
        lines = page.splitlines()
        # Footnotes follow at least two blank lines at the end of each page.
        for i, line in enumerate(lines):
            if (i >= 2 and not lines[i-1].strip() and not lines[i-2].strip()
                    and re.match(r"^\s*\d+\)", line)):
                lines = lines[:i]
                break
        for line in lines:
            clean = line.strip()
            if not clean or re.match(r"^(Dziennik Ustaw|©Kancelaria Sejmu|\d{4}-\d{2}-\d{2}$)", clean):
                continue
            # Centered headings are not part of the preceding provision.
            if len(line) - len(line.lstrip()) >= 15:
                continue
            body.append(clean)
    text = "\n".join(body)
    first = re.search(r"(?m)^Art\.\s*1\.", text)
    if not first:
        raise ValueError("Could not locate the first article")
    return text[first.start():] + "\n"


def fetch_entry(out: Path, slug: str, base: str, title: str) -> dict:
    consolidated = latest_consolidated(base)
    meta = json.loads(get(f"{API}/{consolidated}"))
    filename = next(t["fileName"] for t in meta["texts"] if t["type"] == "T")
    url = f"{API}/{consolidated}/text/T/{filename}"
    text = pdf_to_text(get(url))
    path = out / f"{slug}.txt"
    path.write_text(text, encoding="utf-8")
    print(f"{title}: {consolidated}, {len(text)} characters")
    return dict(file=path.name, title=title, original=base,
                consolidated=consolidated, source=url,
                retrieved=date.today().isoformat(),
                sha256=hashlib.sha256(text.encode()).hexdigest())


def write_manifest(out: Path, manifest: list) -> None:
    (out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fetch(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    path = out / "manifest.json"
    acts = ACTS.copy()
    if path.exists():
        for entry in json.loads(path.read_text()):
            acts[Path(entry["file"]).stem] = (entry["original"], entry["title"])
    write_manifest(out, [fetch_entry(out, slug, base, title)
                         for slug, (base, title) in acts.items()])


def add_act(out: Path, base: str, slug: str, title: str) -> None:
    if not re.fullmatch(r"DU/\d{4}/[1-9]\d*", base):
        raise ValueError("Use an original ELI address: DU/year/number")
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", slug) or not title.strip():
        raise ValueError("Use a lowercase filename key and a nonempty title")
    manifest = json.loads((out / "manifest.json").read_text())
    if (out / f"{slug}.txt").exists() or any(
        entry["file"] == f"{slug}.txt" or entry["original"] == base or entry["title"] == title
        for entry in manifest
    ):
        raise ValueError("Act, key or title already exists")
    entry = fetch_entry(out, slug, base, title)
    write_manifest(out, [*manifest, entry])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=CORPUS)
    parser.add_argument("--add", nargs=3, metavar=("ELI", "KEY", "TITLE"))
    args = parser.parse_args(argv)
    if args.add:
        add_act(args.out, *args.add)
    else:
        fetch(args.out)


if __name__ == "__main__":
    main()
