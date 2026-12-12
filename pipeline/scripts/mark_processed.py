#!/usr/bin/env python3
"""Record which PDF (by md5) each deck's notes were made from.

Run from the repo root after a deck's notes are written and checked:
    python3 pipeline/scripts/mark_processed.py [--work pipeline/work] KEY [KEY ...]
    python3 pipeline/scripts/mark_processed.py --all     # every deck that has notes

Writes WORK/processed.tsv (KEY<TAB>md5<TAB>PDF path). find_gaps.py compares it with the
PDFs on disk, so a replacement PDF dropped into process/ later shows up as "changed".
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_deck_list import DEFAULT_FOLDERS, load_config, scan  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("keys", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--work", default=os.path.join("pipeline", "work"))
    a = ap.parse_args()
    decks = scan(DEFAULT_FOLDERS, load_config())["decks"]
    path = os.path.join(a.work, "processed.tsv")
    rec = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for ln in f:
                p = ln.rstrip("\n").split("\t")
                if len(p) >= 2:
                    rec[p[0]] = p
    keys = [k for k in decks if os.path.exists(os.path.join(a.work, "notes", k + ".json"))] if a.all else a.keys
    bad = 0
    for k in keys:
        if k not in decks:
            print(f"{k}: no such deck on disk", file=sys.stderr)
            bad = 1
            continue
        if not os.path.exists(os.path.join(a.work, "notes", k + ".json")):
            print(f"{k}: no notes yet, not recorded", file=sys.stderr)
            bad = 1
            continue
        rec[k] = [k, decks[k][5], decks[k][1]]
        print(f"recorded {k} {decks[k][5][:8]} {decks[k][1]}")
    os.makedirs(a.work, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for k in sorted(rec):
            f.write("\t".join(rec[k]) + "\n")
    return bad


if __name__ == "__main__":
    sys.exit(main())
