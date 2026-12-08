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
Exit 0: pass. Exit 1: a rule is violated. Exit 2: input unusable
(including missing keys, which means the check cannot be performed).
"""
import argparse
import json
import sys
from itertools import combinations
from pathlib import Path

ITEMS = ("skeleton_key", "type_key", "colour_key", "visual_key")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cards", help="cards.json with normalized *_key fields")
    args = ap.parse_args()

    try:
        cards = json.loads(Path(args.cards).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: cannot read cards: {e}", file=sys.stderr)
        return 2
    if not isinstance(cards, list) or len(cards) < 2:
        print("error: cards.json must be a list of at least 2 cards", file=sys.stderr)
        return 2
    for i, card in enumerate(cards):
        missing = [k for k in ITEMS if not str(card.get(k, "")).strip()]
        if missing:
            print(f"error: card {i} ({card.get('name', '?')}) lacks {', '.join(missing)}; "
                  "difference check cannot be performed", file=sys.stderr)
            return 2

    failed = False
    for a, b in combinations(cards, 2):
        shared = [k for k in ITEMS if str(a[k]).strip().lower() == str(b[k]).strip().lower()]
        label = f"{a.get('name', '?')} vs {b.get('name', '?')}"
        if len(shared) > 1:
            failed = True
            print(f"FAIL {label}: share {len(shared)} items ({', '.join(shared)}); at most 1 allowed")
        else:
            print(f"OK   {label}: share {len(shared)} item(s)")
    for card in cards:
        ref = card.get("reference_shared")
        if ref is not None and int(ref) > 1:
            failed = True
            print(f"FAIL {card.get('name', '?')}: shares {ref} items with its reference; at most 1 allowed")
    print("difference check:", "FAIL" if failed else "pass")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
