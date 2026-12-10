#!/usr/bin/env python3
"""Render actual offline CLI output as PNGs (macOS Chrome, no new dependencies)."""
import html
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
OUT = ROOT / "docs/img"
ENV = dict(os.environ, HF_HOME=str(ROOT / ".cache/huggingface"),
           HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
ENV.pop("ANTHROPIC_API_KEY", None)


def run(*args):
    return subprocess.check_output(args, cwd=ROOT, env=ENV, text=True)


def render(temp, filename, title, subtitle, command, output, height):
    page = temp / (filename + ".html")
    # Escape terminal output before embedding it. No remote assets or scripts.
    page.write_text(f"""<!doctype html><meta charset="utf-8">
<style>
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 28px; background: #101923; color: #edf3fa;
       font: 15px/1.5 Menlo, monospace; }}
h1 {{ font-size: 24px; margin: 0 0 6px; color: #9de4d4; }}
p {{ color: #b4c5d8; margin: 0 0 20px; }}
pre {{ margin: 0; padding: 20px; background: #192735; border: 1px solid #35475a;
       border-radius: 10px; white-space: pre-wrap; overflow-wrap: anywhere; }}
.command {{ color: #9de4d4; }}
</style>
<h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p>
<pre><span class="command">$ {html.escape(command)}</span>

{html.escape(output.strip())}</pre>""", encoding="utf-8")
    subprocess.run([str(CHROME), "--headless=new", "--disable-gpu",
                    "--hide-scrollbars", "--disable-background-networking",
                    "--disable-component-update", "--disable-sync", "--no-first-run",
                    "--no-default-browser-check", "--host-resolver-rules=MAP * ~NOTFOUND",
                    f"--user-data-dir={temp / 'profile'}",
                    f"--window-size=1000,{height}",
                    f"--screenshot={OUT / filename}", page.as_uri()],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    demo = run("make", "demo")
    blocks = re.findall(r"^Q: .*?^Trace: [^\n]+", demo, re.M | re.S)
    if len(blocks) != 4 or "https://api.sejm.gov.pl/" not in blocks[0]:
        raise RuntimeError("Expected cited demo output")
    if "routed: refused before retrieval" not in blocks[-1]:
        raise RuntimeError("Expected routing refusal")
    question = "Co dzieje się z niedoborem wpływów z opłat za dany budynek po zakończeniu roku?"
    args = (".venv/bin/python", "-m", "cited_rag.cli", "ask", question,
            "--rerank", "--retrieval-only")
    refusal = run(*args).strip()
    if "Brak podstawy w dostarczonych przepisach." not in refusal:
        raise RuntimeError("Expected evidence refusal")
    if "routed: refused before retrieval" in refusal:
        raise RuntimeError("Expected refusal after retrieval")
    # Select the actual query output; command is shown separately for readability.
    query = refusal[refusal.index("Q: "):]
    funnel = run("make", "-s", "route-funnel")
    lines = "\n".join(line for line in funnel.splitlines()
                      if line.startswith("routing funnel "))
    if len(lines.splitlines()) != 3:
        raise RuntimeError("Expected three funnel metrics")
    with tempfile.TemporaryDirectory(dir=ROOT / ".cache") as directory:
        temp = Path(directory)
        render(temp, "01-cited-demo.png", "01 / Evidence found",
               "make demo · first question, all three displayed candidates · no API key",
               "make demo", blocks[0], 720)
        render(temp, "02-refusals.png", "02 / When the system refuses",
               "Out of scope (routing) and insufficient evidence (a false refusal on the test set)",
               "make demo (last question); ask --rerank --retrieval-only (test q06)",
               blocks[-1] + "\n\n" + query, 510)
        render(temp, "03-routing-funnel.png", "03 / Independent refusal benchmark",
               "Frozen set of 60 questions · 30 in scope / 30 out of scope · no API key",
               "make route-funnel", lines, 320)


if __name__ == "__main__":
    main()
