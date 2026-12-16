"""Tests for tools/check_difference.py and tools/build_comparison.py.

Standard library only. Run from the package root:

    python3 -m unittest discover -s tests -v
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
EXAMPLES = ROOT / "examples"
CHECK = TOOLS / "check_difference.py"
BUILD = TOOLS / "build_comparison.py"
EXAMPLE_PAGES = [EXAMPLES / "pages" / f"page-{x}.html" for x in "abc"]
EXAMPLE_TITLE = "Fern & Field — design directions"

sys.path.insert(0, str(TOOLS))
import build_comparison
import check_difference


def run(script, *args, encoding=None, cwd=None):
    """Run a tool as a user would; return (exit code, stdout, stderr)."""
    env = dict(os.environ)
    env.pop("PYTHONUTF8", None)
    if encoding:
        env["PYTHONIOENCODING"] = encoding
    proc = subprocess.run([sys.executable, str(script), *map(str, args)],
                          capture_output=True, env=env, cwd=cwd, check=False)
    return (proc.returncode,
            proc.stdout.decode(encoding or "utf-8", "replace"),
            proc.stderr.decode(encoding or "utf-8", "replace"))


def card(name, skeleton, type_, colour, visual, **extra):
    data = {"name": name, "skeleton_key": skeleton, "type_key": type_,
            "colour_key": colour, "visual_key": visual}
    data.update(extra)
    return data


DISTINCT = [
    card("A", "ledger", "serif", "cream-green", "illustration"),
    card("B", "sidebar-grid", "grotesk", "white-blue", "status-tiles"),
    card("C", "single-column", "mono", "dark-gold", "photo"),
]


class TempDirCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write_json(self, data, name="cards.json", encoding="utf-8"):
        path = self.tmp / name
        path.write_bytes(json.dumps(data, ensure_ascii=False).encode(encoding))
        return path

    def assertNoTraceback(self, stderr):
        self.assertNotIn("Traceback", stderr)


class DifferenceCheck(TempDirCase):
    def check(self, cards, **kw):
        return run(CHECK, self.write_json(cards), **kw)

    def test_bundled_example_passes(self):
        code, out, err = run(CHECK, EXAMPLES / "cards.json")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count("OK   "), 3)
        self.assertIn("difference check: pass", out)

    def test_distinct_cards_pass(self):
        code, out, _ = self.check(DISTINCT)
        self.assertEqual(code, 0)
        self.assertIn("difference check: pass", out)

    def test_one_shared_item_is_allowed(self):
        cards = [dict(DISTINCT[0]), dict(DISTINCT[1], type_key="serif")]
        code, out, _ = self.check(cards)
        self.assertEqual(code, 0)
        self.assertIn("share 1 item(s)", out)

    def test_two_shared_items_fail(self):
        cards = [dict(DISTINCT[0]),
                 dict(DISTINCT[1], type_key="serif", colour_key="cream-green")]
        code, out, _ = self.check(cards)
        self.assertEqual(code, 1)
        self.assertIn("FAIL A vs B: share 2 items (type_key, colour_key)", out)
        self.assertIn("difference check: FAIL", out)

    def test_same_key_in_other_spelling_counts_as_shared(self):
        # case, runs of spaces, and full-width letters are one key
        cards = [card("A", "Sidebar  Grid", "Serif Display", "x1", "y1"),
                 card("B", "sidebar grid", "ｓｅｒｉｆ　ｄｉｓｐｌａｙ", "x2", "y2")]
        code, out, _ = self.check(cards)
        self.assertEqual(code, 1)
        self.assertIn("share 2 items (skeleton_key, type_key)", out)

    def test_null_key_is_unusable_not_a_rule_result(self):
        # Two nulls used to compare equal as the text "None".
        cards = [dict(DISTINCT[0], type_key=None, colour_key=None),
                 dict(DISTINCT[1], type_key=None, colour_key=None)]
        code, out, err = self.check(cards)
        self.assertEqual(code, 2)
        self.assertIn("card 0 (A) lacks type_key, colour_key", err)
        self.assertIn("card 1 (B) lacks type_key, colour_key", err)
        self.assertNotIn("difference check:", out)

    def test_missing_and_blank_keys_are_unusable(self):
        missing = {k: v for k, v in DISTINCT[0].items() if k != "visual_key"}
        blank = dict(DISTINCT[1], skeleton_key="   ")
        code, _, err = self.check([missing, blank])
        self.assertEqual(code, 2)
        self.assertIn("card 0 (A) lacks visual_key", err)
        self.assertIn("card 1 (B) lacks skeleton_key", err)

    def test_non_text_key_is_unusable(self):
        cards = [dict(DISTINCT[0], colour_key=3),
                 dict(DISTINCT[1], visual_key=["a", "b"])]
        code, _, err = self.check(cards)
        self.assertEqual(code, 2)
        self.assertIn("non-text value for colour_key", err)
        self.assertIn("non-text value for visual_key", err)

    def test_card_that_is_not_an_object(self):
        code, _, err = self.check([DISTINCT[0], "B", 3])
        self.assertEqual(code, 2)
        self.assertIn("card 1 is not a JSON object", err)
        self.assertIn("card 2 is not a JSON object", err)
        self.assertNoTraceback(err)

    def test_not_a_list_or_too_short(self):
        for data in ({"cards": DISTINCT}, [DISTINCT[0]], [], "x", None):
            with self.subTest(data=data):
                code, _, err = self.check(data)
                self.assertEqual(code, 2)
                self.assertIn("list of at least 2 cards", err)
                self.assertNoTraceback(err)

    def test_reference_shared_values(self):
        cases = [(0, 0), (1, 0), (None, 0), ("1", 0), (2, 1), ("2", 1), (4, 1),
                 ("two", 2), (1.9, 2), (True, 2), (-1, 2), (5, 2), ([2], 2), ("", 2)]
        for value, expected in cases:
            with self.subTest(reference_shared=value):
                cards = [dict(DISTINCT[0], reference_shared=value), DISTINCT[1]]
                code, out, err = self.check(cards)
                self.assertEqual(code, expected, out + err)
                self.assertNoTraceback(err)
                if expected == 1:
                    self.assertIn("with its reference; at most 1 allowed", out)
                if expected == 2:
                    self.assertIn("unusable reference_shared", err)

    def test_unreadable_files(self):
        missing = self.tmp / "nope.json"
        broken = self.tmp / "broken.json"
        broken.write_text("[{", encoding="utf-8")
        utf16 = self.write_json(DISTINCT, "utf16.json", encoding="utf-16")
        for path in (missing, broken, utf16, self.tmp):
            with self.subTest(path=path.name):
                code, _, err = run(CHECK, path)
                self.assertEqual(code, 2)
                self.assertIn("cannot read cards", err)
                self.assertNoTraceback(err)

    def test_utf8_file_with_byte_order_mark(self):
        path = self.tmp / "bom.json"
        path.write_bytes(b"\xef\xbb\xbf" + json.dumps(DISTINCT).encode("utf-8"))
        code, out, err = run(CHECK, path)
        self.assertEqual(code, 0, err)
        self.assertIn("difference check: pass", out)

    def test_output_on_a_legacy_code_page(self):
        # The bundled names contain U+2014, which cp1252 can encode but
        # cp932 and ascii cannot. The result must stay 0, never a crash.
        for encoding in ("cp932", "cp1252", "ascii"):
            with self.subTest(encoding=encoding):
                code, out, err = run(CHECK, EXAMPLES / "cards.json", encoding=encoding)
                self.assertEqual(code, 0, err)
                self.assertIn("difference check: pass", out)
                self.assertNoTraceback(err)

    def test_non_ascii_names_in_error_messages_on_a_legacy_code_page(self):
        cards = [dict(DISTINCT[0], name="案A — 台帳", type_key=None), DISTINCT[1]]
        code, _, err = self.check(cards, encoding="ascii")
        self.assertEqual(code, 2)
        self.assertIn("lacks type_key", err)
        self.assertNoTraceback(err)

    def test_normalise(self):
        n = check_difference.normalise
        self.assertEqual(n("  Serif\tDisplay \n"), "serif display")
        self.assertEqual(n("ＡＢＣ"), "abc")
        self.assertNotEqual(n("serif"), n("sans"))


class Outline(HTMLParser):
    """Collect what the structure tests need from a generated page."""
    VOID = frozenset({"meta", "input", "br", "hr", "img", "link"})

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.problems = [], []
        self.ids, self.label_for, self.tags = [], [], []
        self.iframes, self.styles, self.html_attrs = [], [], {}
        self.text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append(tag)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if "style" in attrs:
            self.styles.append(attrs["style"])
        if tag == "label":
            self.label_for.append(attrs.get("for"))
        if tag == "iframe":
            self.iframes.append(attrs)
        if tag == "html":
            self.html_attrs = attrs
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.problems.append(f"unexpected </{tag}> inside {self.stack[-3:]}")
        else:
            self.stack.pop()

    def handle_data(self, data):
        self.text.append(data)


def outline(text):
    parser = Outline()
    parser.feed(text)
    parser.close()
    return parser


def luminance(colour):
    """Relative luminance of an opaque #rgb / #rrggbb colour (WCAG 2.x)."""
    digits = colour.lstrip("#")
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    channels = []
    for i in (0, 2, 4):
        c = int(digits[i:i + 2], 16) / 255
        channels.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """WCAG contrast ratio of two colours, 1.0 to 21.0."""
    lighter, darker = sorted((luminance(a), luminance(b)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


class ComparisonPage(TempDirCase):
    def page(self, name, body="<h1>Hello</h1>"):
        path = self.tmp / name
        path.write_text(body, encoding="utf-8")
        return path

    def build(self, *args, **kw):
        out = self.tmp / "out.html"
        code, stdout, stderr = run(BUILD, *args, "-o", out, **kw)
        return code, stdout, stderr, out

    def test_bundled_example_is_up_to_date(self):
        text, count = build_comparison.build(
            [str(p) for p in EXAMPLE_PAGES], str(EXAMPLES / "cards.json"),
            EXAMPLE_TITLE, "en")
        committed = (EXAMPLES / "comparison.html").read_bytes().decode("utf-8")
        self.assertEqual(count, 3)
        self.assertEqual(text, committed.replace("\r\n", "\n"),
                         "examples/comparison.html is stale; rebuild it with "
                         "the command in the README")

    def test_structure_of_the_generated_page(self):
        code, stdout, stderr, out = self.build(
            "--cards", EXAMPLES / "cards.json", "--title", EXAMPLE_TITLE, *EXAMPLE_PAGES)
        self.assertEqual(code, 0, stderr)
        raw = out.read_bytes()
        self.assertNotIn(b"\r", raw)
        self.assertIn(f"({len(raw)} bytes, 3 directions)", stdout)
        doc = outline(raw.decode("utf-8"))
        self.assertEqual(doc.problems, [])
        self.assertEqual(doc.stack, [])
        self.assertEqual(len(doc.ids), len(set(doc.ids)), "duplicate id")
        self.assertEqual(doc.html_attrs.get("lang"), "en")
        # every switch label points at an existing radio button
        self.assertEqual(doc.label_for, ["view-all", "view-1", "view-2", "view-3"])
        for target in doc.label_for:
            self.assertIn(target, doc.ids)
        for n in (1, 2, 3):
            self.assertIn(f"col-{n}", doc.ids)
            self.assertIn(f"col-{n}-h", doc.ids)
        # the frame itself runs no script and loads nothing from outside
        self.assertNotIn("script", doc.tags)
        self.assertNotIn("link", doc.tags)
        self.assertNotIn("img", doc.tags)
        self.assertIn("default-src 'none'", raw.decode("utf-8"))
        self.assertEqual(len(doc.iframes), 3)
        for frame in doc.iframes:
            self.assertEqual(frame.get("sandbox"), "allow-same-origin")
            self.assertTrue(frame.get("title"))
            self.assertIn("<!DOCTYPE html>", frame.get("srcdoc", ""))
            self.assertNotIn("src", frame)

    def test_two_and_four_pages(self):
        pages = [self.page(f"p{i}.html") for i in range(4)]
        for count in (2, 4):
            with self.subTest(count=count):
                code, _, stderr, out = self.build(*pages[:count])
                self.assertEqual(code, 0, stderr)
                doc = outline(out.read_text(encoding="utf-8"))
                self.assertEqual(len(doc.iframes), count)
                self.assertEqual(len(doc.label_for), count + 1)
                self.assertIn(f"repeat({count}, minmax(0, 1fr))",
                              out.read_text(encoding="utf-8"))

    def test_wrong_number_of_pages(self):
        pages = [self.page(f"p{i}.html") for i in range(5)]
        for count in (1, 5):
            with self.subTest(count=count):
                code, _, stderr, out = self.build(*pages[:count])
                self.assertEqual(code, 2)
                self.assertIn("give 2 to 4 direction pages", stderr)
                self.assertFalse(out.exists())

    def test_lang_option(self):
        a, b = self.page("a.html"), self.page("b.html")
        code, _, stderr, out = self.build("--lang", "ja", a, b)
        self.assertEqual(code, 0, stderr)
        doc = outline(out.read_text(encoding="utf-8"))
        self.assertEqual(doc.html_attrs.get("lang"), "ja")
        # fragments are wrapped in a document that carries the same tag
        self.assertIn('<html lang="ja">', doc.iframes[0]["srcdoc"])

    def test_bad_lang_is_rejected(self):
        a, b = self.page("a.html"), self.page("b.html")
        for value in ('en" onload="x', "", "日本語", "e"):
            with self.subTest(lang=value):
                code, _, stderr, out = self.build("--lang", value, a, b, encoding="ascii")
                self.assertEqual(code, 2)
                self.assertIn("--lang must be a language tag", stderr)
                self.assertNoTraceback(stderr)
                self.assertFalse(out.exists())

    def test_full_documents_are_embedded_unchanged(self):
        full = "<!DOCTYPE html>\n<html lang=\"fr\"><body><p>Bonjour</p></body></html>\n"
        a, b = self.page("a.html", full), self.page("b.html")
        code, _, stderr, out = self.build(a, b)
        self.assertEqual(code, 0, stderr)
        doc = outline(out.read_text(encoding="utf-8"))
        self.assertEqual(doc.iframes[0]["srcdoc"], full)

    def test_crlf_and_bom_pages_give_the_same_output(self):
        body = "<h1>One</h1>\n<p>Two</p>\n"
        (self.tmp / "unix").mkdir()
        (self.tmp / "windows").mkdir()
        lf = self.page("unix/page.html", body)
        crlf = self.tmp / "windows" / "page.html"
        crlf.write_bytes(b"\xef\xbb\xbf" + body.replace("\n", "\r\n").encode("utf-8"))
        other = self.page("other.html")
        first, _ = build_comparison.build([str(lf), str(other)], None, "t", "en")
        second, _ = build_comparison.build([str(crlf), str(other)], None, "t", "en")
        self.assertEqual(first, second)
        self.assertNotIn("\r", second)
        self.assertNotIn("﻿", second)

    def test_unusable_inputs_write_nothing(self):
        a, b = self.page("a.html"), self.page("b.html")
        not_utf8 = self.tmp / "sjis.html"
        not_utf8.write_bytes("<p>日本語</p>".encode("cp932"))
        two = [{"name": "A"}, {"name": "B"}]
        cases = {
            "missing page": ([a, self.tmp / "nope.html"], "page not found"),
            "page is not UTF-8": ([a, not_utf8], "is not UTF-8 text"),
            "cards missing": (["--cards", self.tmp / "nope.json", a, b], "cannot read cards"),
            "cards broken": (["--cards", self.page("c.json", "[{"), a, b], "cannot read cards"),
            "cards count": (["--cards", self.write_json(two + two, "four.json"), a, b],
                            "must match the number of pages (4 cards, 2 pages)"),
            "cards not a list": (["--cards", self.write_json({"name": "A"}, "dict.json"), a, b],
                                 "must be a JSON list of objects"),
            "card not an object": (["--cards", self.write_json(["A", "B"], "text.json"), a, b],
                                   "must be a JSON list of objects"),
        }
        for label, (args, message) in cases.items():
            with self.subTest(case=label):
                code, _, stderr, out = self.build(*args)
                self.assertEqual(code, 2)
                self.assertIn(message, stderr)
                self.assertNoTraceback(stderr)
                self.assertFalse(out.exists())

    def test_output_that_cannot_be_written(self):
        a, b = self.page("a.html"), self.page("b.html")
        code, _, stderr = run(BUILD, a, b, "-o", self.tmp / "no-such-dir" / "out.html")
        self.assertEqual(code, 2)
        self.assertIn("cannot write", stderr)
        self.assertNoTraceback(stderr)

    def test_card_text_is_escaped(self):
        a, b = self.page("a.html"), self.page("b.html")
        nasty = '<img src=x onerror=alert(1)> "quoted" & more'
        cards = [{"name": nasty, "north_star": nasty, "tone": nasty,
                  "type": nasty, "summary": nasty}, {"name": "B"}]
        code, _, stderr, out = self.build("--cards", self.write_json(cards),
                                          "--title", nasty, a, b)
        self.assertEqual(code, 0, stderr)
        doc = outline(out.read_text(encoding="utf-8"))
        self.assertEqual(doc.problems, [])
        self.assertNotIn("img", doc.tags)
        self.assertEqual(doc.iframes[0]["title"], nasty)
        self.assertIn(nasty, "".join(doc.text))

    def test_palette_entries_reach_a_style_attribute_only_when_plain_colours(self):
        a, b = self.page("a.html"), self.page("b.html")
        good = ["#f5efe3", "#FFF", "rebeccapurple", "rgb(10 20 30 / 50%)",
                "hsl(120, 40%, 30%)", "oklch(60% 0.1 200)"]
        bad = ["red;background:url(//example.invalid/x)", '#fff" onmouseover="x',
               "url(javascript:alert(1))", "expression(alert(1))", "#12", "", 7]
        cards = [{"name": "A", "palette": good + bad}, {"name": "B", "palette": "#123456"}]
        code, _, stderr, out = self.build("--cards", self.write_json(cards), a, b)
        self.assertEqual(code, 0, stderr)
        doc = outline(out.read_text(encoding="utf-8"))
        self.assertEqual(doc.problems, [])
        self.assertEqual(doc.styles, [f"background:{c}" for c in good] + ["background:#123456"])
        shown = "".join(doc.text)
        for entry in good + [str(x) for x in bad if x != ""]:
            self.assertIn(entry, shown)
        self.assertNotIn("onmouseover", " ".join(doc.styles))

    def test_palette_of_an_unexpected_shape_is_ignored(self):
        a, b = self.page("a.html"), self.page("b.html")
        cards = [{"name": "A", "palette": 5}, {"name": "B", "palette": {"x": "#fff"}}]
        code, _, stderr, out = self.build("--cards", self.write_json(cards), a, b)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(outline(out.read_text(encoding="utf-8")).styles, [])

    def test_view_switch_rules(self):
        inputs, labels, rules = build_comparison.view_switch(["A", "B"])
        self.assertEqual(inputs.count('type="radio"'), 3)
        self.assertEqual(inputs.count(" checked"), 1)
        self.assertIn('id="view-all" checked', inputs)
        self.assertIn('<label for="view-2">B</label>', labels)
        self.assertIn("#view-1:checked ~ .grid .col:not(#col-1)", rules)
        self.assertIn("#view-2:checked ~ .grid .col:not(#col-2)", rules)
        self.assertIn("#view-2:focus-visible ~ .views label[for=\"view-2\"]", rules)

    def test_frame_colours_meet_wcag_contrast(self):
        c = build_comparison.CHROME
        text_pairs = [("ink", "page"), ("muted", "page"), ("ink", "surface"),
                      ("body", "surface"), ("surface", "ink")]
        for fg, bg in text_pairs:  # WCAG 2.2 SC 1.4.3: text 4.5:1
            with self.subTest(text=fg, on=bg):
                self.assertGreaterEqual(contrast(c[fg], c[bg]), 4.5)
        edge_pairs = [("control", "surface"), ("control", "page"),
                      ("focus", "page"), ("focus", "surface")]
        for fg, bg in edge_pairs:  # WCAG 2.2 SC 1.4.11: controls and focus 3:1
            with self.subTest(edge=fg, against=bg):
                self.assertGreaterEqual(contrast(c[fg], c[bg]), 3.0)

    def test_example_pages_text_contrast(self):
        # Every text colour the bundled sample pages use, on its background
        # (WCAG 2.2 SC 1.4.3: 4.5:1). Each colour must still be in the page,
        # so this fails when a page changes and the list is not updated.
        pairs = {
            "a": [("#22301f", "#f7f3e8"), ("#2e5339", "#f7f3e8"), ("#f7f3e8", "#2e5339")],
            "b": [("#111827", "#eef0f2"), ("#fff", "#1d4ed8"), ("#111827", "#fff"),
                  ("#111827", "#facc15"), ("#fff", "#111827")],
            "c": [("#efe9dc", "#171321"), ("#d4af37", "#171321"), ("#cbb8e8", "#171321")],
        }

        for letter, colours in pairs.items():
            page = (EXAMPLES / "pages" / f"page-{letter}.html").read_text(encoding="utf-8")
            for fg, bg in colours:
                with self.subTest(page=letter, text=fg, on=bg):
                    self.assertIn(fg, page)
                    self.assertIn(bg, page)
                    self.assertGreaterEqual(contrast(fg, bg), 4.5)

    def test_example_page_a_accent_is_not_low_contrast_text(self):
        # The gold is a rule under the label, not the colour of its text:
        # as text on the cream background it measured 2.18:1.
        page = (EXAMPLES / "pages" / "page-a.html").read_text(encoding="utf-8")
        self.assertNotIn("color:#c9a227", page.replace(" ", "").replace("border-color", ""))
        self.assertLess(contrast("#c9a227", "#f7f3e8"), 3.0)


class ContrastHelper(unittest.TestCase):
    def test_known_ratios(self):
        self.assertAlmostEqual(contrast("#000000", "#ffffff"), 21.0, places=6)
        self.assertAlmostEqual(contrast("#ffffff", "#ffffff"), 1.0, places=6)
        self.assertAlmostEqual(contrast("#777777", "#ffffff"), 4.478, places=3)
        self.assertAlmostEqual(contrast("#767676", "#ffffff"), 4.542, places=3)
        self.assertEqual(contrast("#fff", "#000"), contrast("#000000", "#FFFFFF"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
