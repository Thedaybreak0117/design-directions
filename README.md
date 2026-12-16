# design-directions

A [Claude Code](https://code.claude.com/) skill for choosing the design
direction of a page, tool screen, or other visual deliverable — by method,
not by taste drift:

**fix the facts → translate the words → compare three directions → freeze.**

The skill produces three genuinely different directions on one comparison
page, lets the user pick one, and then refines only that direction, with the
chosen attributes frozen so unrequested attributes do not drift during
refinement. It is a method, not a tool integration: no network access, no
tokens or config files, no external media or fonts, no update checks.
Everything it produces is local files.

## Why

Design work with an AI assistant tends to fail in predictable ways: the
brief's vague words ("premium", "clean") are never pinned down, the three
"options" turn out to be the same layout in three colours, and once a
direction is chosen, later refinement rounds quietly change things nobody
asked to change. This skill is a countermeasure for each of those:

- Facts are fixed *before* any design work, including the must-stay elements
  that appear identically in every direction.
- Qualitative words are translated into observable design variables and five
  fixed tone scales before anything is drawn.
- The three directions must pass a mechanical difference check (skeleton,
  type, colour, main visual) before they are rendered.
- The chosen direction is frozen in a written brief; a frozen attribute that
  seems to need changing is reported as a defect, never edited silently.

## The workflow

1. **Step 0 — Fix the product facts.** Write `product-facts.md`: who uses
   it, what it does, the real content, the primary viewport, the single hero
   and primary action, and two explicit lists — attributes that may change
   and elements that must stay. Unknowns are marked "unknown", never filled
   in from a reference product.
2. **Step 1 — Translate qualitative words into design variables.** Each
   vague word becomes concrete decisions (typeface contrast, spacing scale,
   a saturation budget, a scale ratio, …), and the tone is fixed on five 1–5
   scales with a one-line reason each. A word that cannot be translated is
   dropped as a reason.
3. **Step 2 — Write three direction cards and pass the difference check.**
   One card per direction (north star, design engine, skeleton, type,
   colour, main visual, control grammar, memory points, what it drops).
   Any two directions may share at most one of the four difference items —
   skeleton, type, colour, main visual. `tools/check_difference.py` does
   the counting; semantic sameness stays a human judgement.
4. **Step 3 — Render one comparison page and let the user pick.** Each
   direction is a standalone, fully offline HTML page with the same product
   facts and sample data; `tools/build_comparison.py` assembles them into
   one comparison page. The user picks; the choice and reason are recorded.
   Nobody merges directions silently.
5. **Step 4 — Freeze and refine.** The chosen card, fixed tone values, and
   frozen attribute list (with a DESIGN.md-style token section) go into
   `design-brief.md`. Refinement proceeds in screenshot rounds, one main
   problem per round, judging from a real screenshot at the primary
   viewport.

`SKILL.md` is the full method, including the translation table for common
vague words, the fitness gate, the optional reference-library layer, and the
hard exclusions.

## Install

Copy this directory into your Claude Code skills directory:

```sh
mkdir -p ~/.claude/skills
cp -r design-directions ~/.claude/skills/
```

The layout that matters:

```text
design-directions/
├── SKILL.md
└── tools/
    ├── check_difference.py
    └── build_comparison.py
```

Then ask Claude Code to use the design-directions method when a deliverable
needs a design direction chosen or revised. The two tools are plain
Python 3 (standard library only) and can also be run directly, as below.

## Tools

Run the commands in this section and in the Example section below from the
package root (the `design-directions/` directory), so the relative
`tools/…` and `examples/…` paths resolve. (Inside the skill itself, `SKILL.md`
invokes the same tools through `${CLAUDE_SKILL_DIR}`, which Claude Code
expands to the installed skill directory.)

### Difference check

```sh
python3 tools/check_difference.py cards.json
```

`cards.json` is a JSON list of direction cards. Each card carries normalized
keys for the four difference items — `skeleton_key`, `type_key`,
`colour_key`, `visual_key` — and optionally `reference_shared` (how many of
the four items the card shares with a reference source it consulted).

Two keys count as the same after Unicode NFKC folding, case folding, and
collapsing runs of whitespace, so `Serif  Display`, `serif display`, and a
full-width spelling of the same words are one key.

- Exit 0: pass — every pair shares at most one item.
- Exit 1: a rule is violated.
- Exit 2: input unusable (including missing, null, or non-text keys, a
  card that is not an object, or a `reference_shared` that is not a whole
  number from 0 to 4 — the check cannot be performed).

### Comparison page

```sh
python3 tools/build_comparison.py --cards cards.json \
    page-a.html page-b.html page-c.html -o comparison.html
```

Takes 2–4 direction pages (full HTML documents or body fragments), embeds
them in sandboxed `srcdoc` iframes, and writes a single self-contained
comparison page with each card's north star, tone, palette swatches, and
type next to its rendering. No external requests and no scripts.

- The page opens side by side. Side by side, each direction gets only a
  fraction of the window, so the "View" switch at the top (CSS only) can
  also show one direction at the full window width — use that view to
  judge a direction at the primary viewport.
- `--lang ja` sets the language tag of the page and of wrapped fragments
  (default `en`).
- A palette entry that is not a plain CSS colour (hex, a colour name, or
  `rgb()` / `hsl()` / `oklch()`-style notation) is listed as text without
  a swatch.
- Exit 0: page written. Exit 2: input unusable — nothing is written.

## Example

`examples/` contains a complete, fictional worked example for a
plant-watering reminder app ("Fern & Field"): three direction cards in
`examples/cards.json`, three minimal sample pages in `examples/pages/`, and
the generated `examples/comparison.html`.

```sh
python3 tools/check_difference.py examples/cards.json
# OK   A — Botanical Ledger vs B — Metro Grid: share 0 item(s)
# OK   A — Botanical Ledger vs C — Night Conservatory: share 0 item(s)
# OK   B — Metro Grid vs C — Night Conservatory: share 0 item(s)
# difference check: pass

python3 tools/build_comparison.py --cards examples/cards.json \
    --title "Fern & Field — design directions" \
    examples/pages/page-a.html examples/pages/page-b.html \
    examples/pages/page-c.html -o examples/comparison.html
# wrote examples/comparison.html (11879 bytes, 3 directions)
```

## Tests

```sh
python3 -m unittest discover -s tests -v
```

Standard library only. The tests cover both tools: the rules and the
unusable-input cases of the difference check; the structure of the
generated page (balanced markup, no script, sandboxed frames), the
escaping of card text, and the view switch; and the WCAG contrast of the
comparison page's own colours and of the sample pages' text. They also
fail when `examples/comparison.html` is out of date. They do not open a
browser — how a page looks is still judged by eye.

## Notes and limits

- The difference check counts normalized keys only. Two directions can pass
  the count and still *be* the same design — semantic sameness stays a human
  judgement, as the skill states.
- The skill never picks a direction for the user, and a merged variant
  counts as a new direction that goes back through the difference check.
- Third-party design material, if consulted at all, is read as text only
  and never executed; only its method may inform a direction.

## License

MIT — see `LICENSE`.

---

## 日本語の概要

ページやツール画面などのデザインの方向を決めるための Claude Code
スキルです。進め方は「事実を固定する → 曖昧な言葉を設計変数に翻訳する
→ 本当に異なる3方向を1ページで比較する → 選んだ方向を凍結する」の
4段階。曖昧な言葉（「高級」「簡潔」など）は数値化できる判断に置き換え、
3方向は骨格・書体・色・主視覚の差分チェック（同梱の
`check_difference.py`）を通してから描きます。選んだ方向は凍結リストに
書き、後の仕上げで頼まれていない属性が勝手に変わらないようにします。
同梱の `build_comparison.py` がオフラインの比較ページを生成します。
ネットワークアクセスも外部フォントも使わず、成果物はすべてローカル
ファイルです。架空の題材による実例が `examples/` にあります。
