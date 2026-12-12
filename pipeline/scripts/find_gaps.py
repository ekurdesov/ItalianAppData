#!/usr/bin/env python3
"""Gap check: which class sessions have no deck, which decks are duplicates, and how far
each deck has got through the pipeline.

Run from the repo root:
    python3 pipeline/scripts/find_gaps.py [--work pipeline/work] [EXTRA_FOLDER ...]

Expected sessions per unit = 1 .. the highest session number seen for that unit, in the
deck file names or in the published index.json (so it cannot know about sessions after
the last one it has seen, e.g. a unit whose later decks never arrived).

Report sections:
  MISSING DECK, lesson exists     session has a published lesson but no PDF deck
                                  (authored from older files; drop a real deck in process/)
  MISSING ENTIRELY                no deck and no lesson
  UNITS WITHOUT DECKS             units 1..11 with no deck at all
  DUPLICATES / REPLACEMENTS       from the same md5 check as make_deck_list.py
  PIPELINE PROGRESS               decks with no render, no notes, lessons with no content
                                  decks found on disk but missing from WORK/decks.tsv
                                  (run make_deck_list.py), and decks whose PDF changed
                                  since mark_processed.py recorded it (a replacement)
Exit code 0 always (it is a report), unless the repo root is wrong.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_deck_list import (DEFAULT_FOLDERS, course_order, lesson_file, lesson_id,  # noqa: E402
                            load_config, load_index_lessons, scan, split_key)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*", help="extra folders to scan after IT/ and process/")
    ap.add_argument("--work", default=os.path.join("pipeline", "work"))
    a = ap.parse_args()
    if not os.path.isdir("IT") and not os.path.isdir("process"):
        sys.exit("run this from the repo root (IT/ and process/ not found)")

    config = load_config()
    folders = DEFAULT_FOLDERS + [os.path.normpath(f) for f in a.folders if os.path.normpath(f) not in DEFAULT_FOLDERS]
    r = scan(folders, config)
    decks = r["decks"]
    order = course_order(list(decks), config.get("place_before", {}))
    lessons = {l["id"]: l for l in load_index_lessons()}

    deck_sessions, lesson_sessions = {}, {}
    for k in decks:
        u, s, _ = split_key(k)
        deck_sessions.setdefault(u, set()).add(s)
    for lid in lessons:
        try:
            u, s = lid.split("-L", 1)[1].split("-")
            u, s = int(u), int(s.rstrip("b"))
        except ValueError:
            continue
        lesson_sessions.setdefault(u, set()).add(s)

    units = sorted(set(deck_sessions) | set(lesson_sessions) | {int(u) for u in config.get("units", {})})
    print("== SESSIONS PER UNIT (expected = 1..highest seen) ==")
    missing_with_lesson, missing_entirely, no_decks = [], [], []
    for u in units:
        have = deck_sessions.get(u, set())
        lessons_u = lesson_sessions.get(u, set())
        top = max(have | lessons_u or {0})
        if not have:
            no_decks.append(u)
        for s in range(1, top + 1):
            if s in have:
                continue
            lid = f"A1-L{u}-{s}"
            (missing_with_lesson if lid in lessons else missing_entirely).append(lid)
        title = config.get("units", {}).get(str(u), "")
        print(f"unit {u:>2} {title:<24} decks for sessions {sorted(have) or '-'}; highest seen {top or '-'}")

    print("\n== MISSING DECK, lesson exists (keeps older content) ==")
    print("\n".join(missing_with_lesson) or "none")
    print("\n== MISSING ENTIRELY (no deck, no lesson) ==")
    print("\n".join(missing_entirely) or "none")
    print("\n== UNITS WITHOUT DECKS ==")
    print(", ".join(map(str, no_decks)) or "none")
    print("\n== DUPLICATES / REPLACEMENTS / SKIPPED ==")
    lines = [f"SKIPPED: {p}: {w}" for p, w in r["skipped"]] + r["info"] + ["WARNING: " + w for w in r["warnings"]] + r["conflicts"]
    print("\n".join(lines) or "none")
    for n in config.get("notes", []):
        print("NOTE: " + n)

    print("\n== PIPELINE PROGRESS (work dir: %s) ==" % a.work)
    listed = []
    tsv = os.path.join(a.work, "decks.tsv")
    if os.path.exists(tsv):
        with open(tsv, encoding="utf-8") as f:
            listed = [ln.split("\t")[0] for ln in f if ln.strip() and not ln.startswith("#")]
    not_listed = [k for k in order if k not in listed]
    no_render = [k for k in order if not os.path.exists(os.path.join(a.work, "img", k, "sheet-00.jpg"))]
    no_notes = [k for k in order if not os.path.exists(os.path.join(a.work, "notes", k + ".json"))]
    no_content = [lesson_id(k) for k in order if not os.path.exists(os.path.join(a.work, "content", lesson_file(k)))]
    processed = {}
    ptsv = os.path.join(a.work, "processed.tsv")
    if os.path.exists(ptsv):
        with open(ptsv, encoding="utf-8") as f:
            for ln in f:
                parts = ln.rstrip("\n").split("\t")
                if len(parts) >= 2 and not ln.startswith("#"):
                    processed[parts[0]] = parts[1]
    changed = [f"{k} ({decks[k][1]})" for k in order if k in processed and processed[k] != decks[k][5]]
    unmarked = [k for k in order if k not in processed and k not in no_notes]
    plan_path = os.path.join(a.work, "lessons_plan.json")
    if os.path.exists(plan_path):
        import json
        with open(plan_path, encoding="utf-8") as f:
            plan = json.load(f)
        no_deck_content = [p["id"] for p in plan if not p.get("deck")
                           and not os.path.exists(os.path.join(a.work, "content", p["file"]))]
        if no_deck_content:
            print("lessons with no deck and no content file (assembler must keep the published lesson): "
                  + " ".join(no_deck_content))
    print("not yet in decks.tsv (run make_deck_list.py): " + (" ".join(not_listed) or "none"))
    print("not rendered: " + (" ".join(no_render) or "none"))
    print("no notes:     " + (" ".join(no_notes) or "none"))
    print("no content:   " + (" ".join(no_content) or "none"))
    print("PDF changed since its notes were made (replacement: redo story 2.1): " + ("; ".join(changed) or "none"))
    if unmarked:
        print("notes exist but not recorded in processed.tsv (run mark_processed.py): " + " ".join(unmarked))
    return 0


if __name__ == "__main__":
    sys.exit(main())
