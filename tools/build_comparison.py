#!/usr/bin/env python3
"""Build one offline comparison page from 2-4 direction pages.

Usage:
    python3 build_comparison.py [--cards cards.json] [--title TITLE]
                                [-o comparison.html] page1.html page2.html page3.html

Each page may be a full standalone HTML document or a body fragment
(fragments are wrapped in a minimal document). Pages are embedded with
sandboxed srcdoc iframes, so the output is a single self-contained file
with no external requests.

cards.json (optional) is a JSON list aligned with the page arguments:
    [{"name": "A — ...", "north_star": "...", "tone": "...",
      "palette": ["#f5efe3", "#b3402a"], "type": "...", "summary": "..."}]
Missing fields are simply omitted from the card summary.
"""
import argparse
import html
import json
import sys
from pathlib import Path


def as_document(text: str) -> str:
    stripped = text.lstrip()
    if stripped.lower().startswith("<!doctype") or stripped.lower().startswith("<html"):
        return text
    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"UTF-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">"
        "</head><body>\n" + text + "\n</body></html>"
    )


def swatches(palette) -> str:
    if not palette:
        return ""
    chips = "".join(
        f'<span class="chip" style="background:{html.escape(str(c))}"></span>'
        f'<code>{html.escape(str(c))}</code>'
        for c in palette
    )
    return f'<div class="palette">{chips}</div>'


def card_html(card: dict) -> str:
    rows = []
    if card.get("north_star"):
        rows.append(f'<p class="ns">North star: {html.escape(str(card["north_star"]))}</p>')
    if card.get("tone"):
        rows.append(f'<p>Tone: {html.escape(str(card["tone"]))}</p>')
    if card.get("type"):
        rows.append(f'<p>Type: {html.escape(str(card["type"]))}</p>')
    rows.append(swatches(card.get("palette")))
    if card.get("summary"):
        rows.append(f'<p>{html.escape(str(card["summary"]))}</p>')
    return "\n".join(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pages", nargs="+", help="direction page HTML files (2-4)")
    ap.add_argument("--cards", help="JSON file with direction-card summaries")
    ap.add_argument("--title", default="Design directions — comparison")
    ap.add_argument("-o", "--output", default="comparison.html")
    args = ap.parse_args()

    if not 2 <= len(args.pages) <= 4:
        print("error: give 2 to 4 direction pages", file=sys.stderr)
        return 2

    docs = []
    for p in args.pages:
        path = Path(p)
        if not path.is_file():
            print(f"error: page not found: {p}", file=sys.stderr)
            return 2
        docs.append(as_document(path.read_text(encoding="utf-8")))

    cards = []
    if args.cards:
        cards = json.loads(Path(args.cards).read_text(encoding="utf-8"))
        if len(cards) != len(docs):
            print("error: cards.json entries must match the number of pages", file=sys.stderr)
            return 2
    else:
        cards = [{"name": Path(p).stem} for p in args.pages]

    columns = []
    for card, doc in zip(cards, docs):
        name = html.escape(str(card.get("name", "Direction")))
        srcdoc = html.escape(doc, quote=True)
        columns.append(
            f'<section class="col"><h2>{name}</h2><div class="card">{card_html(card)}</div>'
            f'<iframe sandbox="allow-same-origin" srcdoc="{srcdoc}" '
            f'title="{name}"></iframe></section>'
        )

    out = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; frame-src 'self' data:; img-src data:;">
<title>{html.escape(args.title)}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
         background: #eceff3; color: #1c2333; }}
  header {{ padding: 18px 22px 4px; }}
  h1 {{ font-size: 1.25rem; margin: 0 0 4px; }}
  header p {{ margin: 0; color: #5a6478; font-size: .9rem; }}
  .grid {{ display: grid; grid-template-columns: repeat({len(docs)}, 1fr); gap: 14px; padding: 14px; }}
  @media (max-width: 1100px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  .col {{ background: #fff; border: 1px solid #d4dae3; border-radius: 10px; padding: 12px; }}
  .col h2 {{ font-size: 1rem; margin: 0 0 8px; }}
  .card p {{ margin: 2px 0; font-size: .85rem; color: #333c4e; }}
  .card .ns {{ font-weight: 700; color: #1c2333; }}
  .palette {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin: 4px 0; }}
  .chip {{ width: 18px; height: 18px; border-radius: 4px; border: 1px solid #c3cad4; display: inline-block; }}
  .palette code {{ font-size: .75rem; margin-right: 6px; }}
  iframe {{ width: 100%; height: 78vh; border: 1px solid #d4dae3; border-radius: 6px; background: #fff; }}
</style>
</head>
<body>
<header>
  <h1>{html.escape(args.title)}</h1>
  <p>Same product facts, same sample data. Only the design variables change. The direction is chosen by the user.</p>
</header>
<div class="grid">
{chr(10).join(columns)}
</div>
</body>
</html>
"""
    Path(args.output).write_text(out, encoding="utf-8")
    print(f"wrote {args.output} ({len(out.encode('utf-8'))} bytes, {len(docs)} directions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
