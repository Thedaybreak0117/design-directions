#!/usr/bin/env python3
"""Mechanical part of the Step 2 difference check for design-directions.

Reads cards.json (the same file build_comparison.py consumes; extra fields
are ignored there). Each card may carry normalized keys for the four items:
  "skeleton_key", "type_key", "colour_key", "visual_key"
and optionally "reference_shared" (how many of the four items the card
shares with its reference source).

Rules checked (counting only; semantic sameness stays a human judgement):
  - any two directions share at most one of the four items
  - a card shares at most one item with its reference source
Two keys count as the same after Unicode NFKC folding, case folding, and
collapsing runs of whitespace, so "Serif  Display", "serif display" and a
full-width spelling of the same words are one key.

Exit 0: pass. Exit 1: a rule is violated. Exit 2: input unusable
(including missing, null, or non-text keys, which means the check cannot
be performed).
"""
import argparse
import json
import sys
import unicodedata
from itertools import combinations
from pathlib import Path

ITEMS = ("skeleton_key", "type_key", "colour_key", "visual_key")
_INVALID = object()


def normalise(value: str) -> str:
    """Fold a key for comparison: NFKC, case-insensitive, single spaces."""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def label_of(card: dict) -> str:
    name = card.get("name")
    return str(name) if name not in (None, "") else "?"


def reference_shared(card: dict):
    """Return the count as an int, None when absent, or _INVALID."""
    ref = card.get("reference_shared")
    if ref is None:
        return None
    if isinstance(ref, bool):
        return _INVALID
    if isinstance(ref, str) and ref.strip().isascii() and ref.strip().isdigit():
        ref = int(ref.strip())
    if not isinstance(ref, int) or not 0 <= ref <= len(ITEMS):
        return _INVALID
    return ref


def card_problems(index: int, card) -> list:
    """Return the problems that make one card uncheckable (empty = usable)."""
    if not isinstance(card, dict):
        return [(f"card {index} is not a JSON object (got {type(card).__name__}); "
                 "difference check cannot be performed")]
    who = f"card {index} ({label_of(card)})"
    problems = []
    lacking = [k for k in ITEMS
               if card.get(k) is None
               or (isinstance(card[k], str) and not normalise(card[k]))]
    if lacking:
        problems.append(f"{who} lacks {', '.join(lacking)}; "
                        "difference check cannot be performed")
    non_text = [k for k in ITEMS
                if card.get(k) is not None and not isinstance(card[k], str)]
    if non_text:
        problems.append(f"{who} has a non-text value for {', '.join(non_text)} "
                        "(each key must be a short text label); "
                        "difference check cannot be performed")
    if reference_shared(card) is _INVALID:
        problems.append(f"{who} has an unusable reference_shared "
                        f"({card.get('reference_shared')!r}); "
                        f"it must be a whole number from 0 to {len(ITEMS)}")
    return problems


def read_cards(path: str):
    """Return (cards, None) on success or (None, error message)."""
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except OSError as e:
        return None, f"cannot read cards: {e}"
    except UnicodeDecodeError as e:
        return None, f"cannot read cards: {path} is not UTF-8 text ({e.reason})"
    try:
        cards = json.loads(text)
    except json.JSONDecodeError as e:
        return None, f"cannot read cards: {e}"
    if not isinstance(cards, list) or len(cards) < 2:
        return None, "cards.json must be a list of at least 2 cards"
    return cards, None


def main() -> int:
    # Names and keys are often non-ASCII. Never die on a console or pipe
    # whose encoding cannot show them: a crash would exit 1, which this
    # tool reserves for "a rule is violated".
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cards", help="cards.json with normalized *_key fields")
    args = ap.parse_args()

    cards, error = read_cards(args.cards)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    problems = [p for i, card in enumerate(cards) for p in card_problems(i, card)]
    if problems:
        for p in problems:
            print(f"error: {p}", file=sys.stderr)
        return 2

    failed = False
    for a, b in combinations(cards, 2):
        shared = [k for k in ITEMS if normalise(a[k]) == normalise(b[k])]
        label = f"{label_of(a)} vs {label_of(b)}"
        if len(shared) > 1:
            failed = True
            print(f"FAIL {label}: share {len(shared)} items ({', '.join(shared)}); at most 1 allowed")
        else:
            print(f"OK   {label}: share {len(shared)} item(s)")
    for card in cards:
        ref = reference_shared(card)
        if ref is not None and ref > 1:
            failed = True
            print(f"FAIL {label_of(card)}: shares {ref} items with its reference; at most 1 allowed")
    print("difference check:", "FAIL" if failed else "pass")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
