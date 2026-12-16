#!/usr/bin/env python3
"""Build one offline comparison page from 2-4 direction pages.

Usage:
    python3 build_comparison.py [--cards cards.json] [--title TITLE]
                                [--lang LANG] [-o comparison.html]
                                page1.html page2.html page3.html

Each page may be a full standalone HTML document or a body fragment
(fragments are wrapped in a minimal document). Pages are embedded with
sandboxed srcdoc iframes, so the output is a single self-contained file
with no external requests and no scripts.

The page opens side by side. Side by side each direction only gets a
fraction of the window, so the "View" switch at the top can also show one
direction at a time at the full window width -- use that to judge a
direction at the primary viewport.

cards.json (optional) is a JSON list aligned with the page arguments:
    [{"name": "A — ...", "north_star": "...", "tone": "...",
      "palette": ["#f5efe3", "#b3402a"], "type": "...", "summary": "..."}]
Missing fields are simply omitted from the card summary. A palette entry
that is not a plain CSS colour (hex, a colour name, or rgb()/hsl()/
oklch()-style notation) is listed as text without a swatch.

Exit 0: page written. Exit 2: input unusable (nothing is written).
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

# A palette entry is put into a style attribute, so only plain colour
# notations are accepted there; anything else is shown as text only.
_COLOUR = re.compile(
    r"#[0-9a-fA-F]{3,8}"
    r"|[a-zA-Z]{3,32}"
    r"|(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\([0-9a-zA-Z.,%/ +-]{1,80}\)"
)
_LANG = re.compile(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*")

# Colours of the comparison page's own frame (not of the directions).
# tests/test_tools.py measures the contrast of every pair used below.
CHROME = {
    "page": "#eceff3",       # page background
    "surface": "#ffffff",    # column and control background
    "ink": "#1c2333",        # headings, selected control
    "body": "#333c4e",       # card text on surface
    "muted": "#4a5366",      # secondary text on page
    "line": "#d4dae3",       # decorative dividers
    "control": "#6b7488",    # control and swatch outlines
    "focus": "#1d4ed8",      # keyboard focus ring
}


class InputError(Exception):
    """Input that cannot be used; the message is shown and exit code is 2."""


def as_document(text: str, lang: str = "en") -> str:
    stripped = text.lstrip()
    if stripped.lower().startswith("<!doctype") or stripped.lower().startswith("<html"):
        return text
    return (
        f"<!DOCTYPE html>\n<html lang=\"{html.escape(lang, quote=True)}\"><head><meta charset=\"UTF-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">"
        "</head><body>\n" + text + "\n</body></html>"
    )


def swatches(palette) -> str:
    if isinstance(palette, str):
        palette = [palette]
    if not isinstance(palette, (list, tuple)) or not palette:
        return ""
    chips = []
    for c in palette:
        value = str(c).strip()
        if _COLOUR.fullmatch(value):
            chips.append(f'<span class="chip" style="background:{html.escape(value)}"></span>')
        chips.append(f'<code>{html.escape(value)}</code>')
    return f'<div class="palette">{"".join(chips)}</div>'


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
    return "\n".join(r for r in rows if r)


def read_text(path: Path, what: str) -> str:
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except OSError as e:
        raise InputError(f"cannot read {what}: {e}") from e
    except UnicodeDecodeError as e:
        raise InputError(f"cannot read {what}: {path} is not UTF-8 text ({e.reason})") from e
    # Same result for LF and CRLF checkouts of the same page.
    return text.replace("\r\n", "\n").replace("\r", "\n")


def load_cards(path: str, expected: int) -> list:
    try:
        cards = json.loads(read_text(Path(path), "cards"))
    except json.JSONDecodeError as e:
        raise InputError(f"cannot read cards: {e}") from e
    if not isinstance(cards, list) or not all(isinstance(c, dict) for c in cards):
        raise InputError("cards.json must be a JSON list of objects, one per page")
    if len(cards) != expected:
        raise InputError("cards.json entries must match the number of pages "
                         f"({len(cards)} cards, {expected} pages)")
    return cards


def view_switch(names: list) -> tuple:
    """Return (radio inputs, labels, css) for the CSS-only view switch.

    The radios sit before the grid as siblings, so plain sibling
    selectors can show one column at full width without any script.
    """
    inputs = ['<input class="vr" type="radio" name="view" id="view-all" checked>']
    labels = ['<label for="view-all">Side by side</label>']
    checked = ['#view-all:checked ~ .views label[for="view-all"]']
    focused = ['#view-all:focus-visible ~ .views label[for="view-all"]']
    single, hidden = [], []
    for n, name in enumerate(names, start=1):
        inputs.append(f'<input class="vr" type="radio" name="view" id="view-{n}">')
        labels.append(f'<label for="view-{n}">{name}</label>')
        checked.append(f'#view-{n}:checked ~ .views label[for="view-{n}"]')
        focused.append(f'#view-{n}:focus-visible ~ .views label[for="view-{n}"]')
        single.append(f'#view-{n}:checked ~ .grid')
        hidden.append(f'#view-{n}:checked ~ .grid .col:not(#col-{n})')
    rules = (
        f"  {', '.join(checked)} {{ background: {CHROME['ink']}; color: {CHROME['surface']}; border-color: {CHROME['ink']}; }}\n"
        f"  {', '.join(focused)} {{ outline: 3px solid {CHROME['focus']}; outline-offset: 2px; }}\n"
        f"  {', '.join(single)} {{ grid-template-columns: minmax(0, 1fr); }}\n"
        f"  {', '.join(hidden)} {{ display: none; }}"
    )
    return "\n".join(inputs), "".join(labels), rules


def build(pages: list, cards_path, title: str, lang: str) -> tuple:
    """Return (html text, number of directions). Raises InputError."""
    if not 2 <= len(pages) <= 4:
        raise InputError("give 2 to 4 direction pages")
    if not _LANG.fullmatch(lang):
        raise InputError(f"--lang must be a language tag such as en or ja, got: {lang!r}")

    docs = []
    for p in pages:
        path = Path(p)
        if not path.is_file():
            raise InputError(f"page not found: {p}")
        docs.append(as_document(read_text(path, "page"), lang))

    if cards_path:
        cards = load_cards(cards_path, len(docs))
    else:
        cards = [{"name": Path(p).stem} for p in pages]

    names = [html.escape(str(card.get("name") or "Direction")) for card in cards]
    columns = []
    for n, (name, card, doc) in enumerate(zip(names, cards, docs), start=1):
        srcdoc = html.escape(doc, quote=True)
        columns.append(
            f'<section class="col" id="col-{n}" aria-labelledby="col-{n}-h">'
            f'<h2 id="col-{n}-h">{name}</h2><div class="card">{card_html(card)}</div>'
            f'<iframe sandbox="allow-same-origin" srcdoc="{srcdoc}" '
            f'title="{name}"></iframe></section>'
        )
    radios, labels, switch_css = view_switch(names)
    safe_title = html.escape(title)

    out = f"""<!DOCTYPE html>
<html lang="{html.escape(lang, quote=True)}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; frame-src 'self' data:; img-src data:;">
<title>{safe_title}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
         background: {CHROME['page']}; color: {CHROME['ink']}; line-height: 1.5; }}
  header {{ padding: 18px 22px 4px; }}
  h1 {{ font-size: 1.25rem; margin: 0 0 4px; overflow-wrap: anywhere; }}
  header p {{ margin: 0; color: {CHROME['muted']}; font-size: .9rem; }}
  .vr {{ position: absolute; width: 1px; height: 1px; opacity: 0; margin: 0; }}
  .views {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 12px 22px 0; }}
  .views span {{ font-size: .85rem; color: {CHROME['muted']}; }}
  .views label {{ display: inline-flex; align-items: center; min-height: 32px; padding: 4px 12px;
                 border: 1px solid {CHROME['control']}; border-radius: 6px; background: {CHROME['surface']}; color: {CHROME['ink']};
                 font-size: .85rem; cursor: pointer; overflow-wrap: anywhere; }}
  .grid {{ display: grid; grid-template-columns: repeat({len(docs)}, minmax(0, 1fr)); gap: 14px; padding: 14px; }}
  @media (max-width: 1100px) {{ .grid {{ grid-template-columns: minmax(0, 1fr); }} }}
  .col {{ background: {CHROME['surface']}; border: 1px solid {CHROME['line']}; border-radius: 10px; padding: 12px; min-width: 0; }}
  .col h2 {{ font-size: 1rem; margin: 0 0 8px; overflow-wrap: anywhere; }}
  .card p {{ margin: 2px 0; font-size: .85rem; color: {CHROME['body']}; overflow-wrap: anywhere; }}
  .card .ns {{ font-weight: 700; color: {CHROME['ink']}; }}
  .palette {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin: 4px 0; }}
  .chip {{ width: 18px; height: 18px; border-radius: 4px; border: 1px solid {CHROME['control']}; display: inline-block; }}
  .palette code {{ font-size: .75rem; margin-right: 6px; overflow-wrap: anywhere; }}
  iframe {{ display: block; width: 100%; height: 78vh; border: 1px solid {CHROME['line']}; border-radius: 6px; background: {CHROME['surface']}; }}
{switch_css}
</style>
</head>
<body>
<header>
  <h1>{safe_title}</h1>
  <p>Same product facts, same sample data. Only the design variables change. The direction is chosen by the user.</p>
</header>
<main>
{radios}
<div class="views"><span>View:</span>{labels}</div>
<div class="grid">
{chr(10).join(columns)}
</div>
</main>
</body>
</html>
"""
    return out, len(docs)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pages", nargs="+", help="direction page HTML files (2-4)")
    ap.add_argument("--cards", help="JSON file with direction-card summaries")
    ap.add_argument("--title", default="Design directions — comparison")
    ap.add_argument("--lang", default="en",
                    help="language tag of the title and card text, e.g. ja (default: en)")
    ap.add_argument("-o", "--output", default="comparison.html")
    args = ap.parse_args()

    try:
        out, count = build(args.pages, args.cards, args.title, args.lang)
        try:
            # newline="\n": the same bytes on every platform, and the size
            # reported below is the size on disk.
            with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(out)
        except OSError as e:
            raise InputError(f"cannot write {args.output}: {e}") from e
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"wrote {args.output} ({len(out.encode('utf-8'))} bytes, {count} directions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
