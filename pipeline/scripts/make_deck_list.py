#!/usr/bin/env python3
"""Inventory the slide-deck PDFs and write the deck list in course order.

Run from the repo root:
    python3 pipeline/scripts/make_deck_list.py [--work pipeline/work] [EXTRA_FOLDER ...]

Scans IT/ then process/ (then any extra folders given), derives a deck key from each
file name, and writes:
    WORK/decks.tsv          KEY<TAB>PDF path (relative to the repo root), course order
    WORK/order.txt          the keys, one per line, course order
    WORK/lessons_plan.json  every lesson: deck key (or null), lesson id, lesson file,
                            unit, session, and the currently published file if any

Deck key rules (file name -> key):
    "A1 Online L9-4.pdf"        -> L9-4
    "A1 Online L2-3 copy.pdf"   -> L2-3   (" copy" is ignored)
    "A1 Online L4-4 (1).pdf"    -> L4-4b  (a second deck of the same session)
    "A1 Online L10-4 p2.pdf"    -> L10-4b
    "A1 Online L4-4b.pdf"       -> L4-4b
Lesson id = A1-L{unit}-{session}{b}; lesson file = a{unit}l{session}{b}.json.

Same key found twice:
    identical bytes (md5)            -> duplicate, one copy is used, reported
    different bytes, later folder    -> the file in the later folder (process/ after IT/)
                                        is a REPLACEMENT and is used, reported
    different bytes, same folder     -> CONFLICT, reported, exit code 2
Identical bytes under different keys are reported as DUPLICATE CONTENT (a mislabelled
copy). Files listed under "exclude" in pipeline/config/deck_config.json are skipped
with their reason. Exit code 1 means warnings that need a human or agent decision.
"""
import argparse
import hashlib
import json
import os
import re
import sys

ROOT = os.getcwd()
DEFAULT_FOLDERS = ["IT", "process"]
CONFIG = os.path.join("pipeline", "config", "deck_config.json")

NAME_RE = re.compile(r"L\s*(\d+)\s*-\s*(\d+)\s*(b)?(.*?)\.pdf$", re.IGNORECASE)
SECOND_DECK_RE = re.compile(r"^\s*(\(\s*\d+\s*\)|p\s*\.?\s*2|part\s*2|parte\s*2|b|2)\s*$", re.IGNORECASE)
COPY_RE = re.compile(r"^\s*(copy|copia|\(copy\)|-\s*copy)\s*$", re.IGNORECASE)


def load_config():
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    return {"exclude": {}, "place_before": {}, "units": {}}


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_name(fname):
    """Return (unit, session, variant) or None. variant is '' or 'b'."""
    m = NAME_RE.search(fname)
    if not m:
        return None
    unit, session, b, rest = int(m[1]), int(m[2]), m[3], m[4]
    rest = rest.strip()
    if b:
        variant = "b"
        if rest and not COPY_RE.match(rest):
            return None
    elif not rest or COPY_RE.match(rest):
        variant = ""
    elif SECOND_DECK_RE.match(rest):
        variant = "b"
    else:
        return None
    return unit, session, variant


def key_of(unit, session, variant):
    return f"L{unit}-{session}{variant}"


def split_key(key):
    m = re.fullmatch(r"L(\d+)-(\d+)(b?)", key)
    return int(m[1]), int(m[2]), m[3]


def lesson_id(key):
    u, s, b = split_key(key)
    return f"A1-L{u}-{s}{b}"


def lesson_file(key):
    u, s, b = split_key(key)
    return f"a{u}l{s}{b}.json"


def course_order(keys, place_before):
    """Natural order (unit, session, '' before 'b'), then apply place_before rules."""
    out = sorted(keys, key=lambda k: (split_key(k)[0], split_key(k)[1], split_key(k)[2]))
    for k, before in place_before.items():
        if k in out and before in out:
            out.remove(k)
            out.insert(out.index(before), k)
    return out


def scan(folders, config):
    """Scan folders. Returns dict with decks, messages, warnings, conflicts."""
    excl = {os.path.normpath(p): r for p, r in config.get("exclude", {}).items()}
    found = []      # (folder_index, relpath, unit, session, variant, md5)
    skipped = []    # (relpath, reason)
    for fi, folder in enumerate(folders):
        if not os.path.isdir(folder):
            continue
        for fname in sorted(os.listdir(folder)):
            if not fname.lower().endswith(".pdf"):
                continue
            rel = os.path.normpath(os.path.join(folder, fname))
            parsed = parse_name(fname)
            if not parsed:
                skipped.append((rel, "cannot derive a deck key from the file name; rename it to 'A1 Online L{unit}-{session}.pdf'"))
                continue
            found.append((fi, rel, *parsed, md5(rel)))

    info, warnings, conflicts = [], [], []
    by_md5 = {}
    for f in found:
        by_md5.setdefault(f[5], []).append(f)
    # identical content under different keys
    for h, fs in by_md5.items():
        keys = {key_of(*f[2:5]) for f in fs}
        if len(keys) > 1:
            names = ", ".join(f"{f[1]} ({key_of(*f[2:5])})" for f in fs)
            known = [f for f in fs if f[1] in excl]
            line = f"DUPLICATE CONTENT (same md5 {h[:8]}) under different keys: {names}"
            if known:
                info.append(line + " -- known, see deck_config.json exclude")
            else:
                warnings.append(line + " -- open the title slides, decide which key is real, add the wrong file to 'exclude' in pipeline/config/deck_config.json")

    for f in found:
        if f[1] in excl:
            skipped.append((f[1], "excluded: " + excl[f[1]]))
    found = [f for f in found if f[1] not in excl]

    by_key = {}
    for f in found:
        by_key.setdefault(key_of(*f[2:5]), []).append(f)
    decks = {}
    for key, fs in by_key.items():
        fs.sort(key=lambda f: f[0])  # folder order: IT, process, extras
        chosen = fs[0]
        for f in fs[1:]:
            if f[5] == chosen[5]:
                info.append(f"DUPLICATE: {f[1]} is byte-identical to {chosen[1]} (key {key}); using {chosen[1]}")
            elif f[0] > chosen[0]:
                info.append(f"REPLACEMENT: {f[1]} replaces {chosen[1]} for {key} (different content, later folder)")
                chosen = f
            else:
                conflicts.append(f"CONFLICT: {chosen[1]} and {f[1]} both map to {key} with different content in the same folder")
        decks[key] = chosen
    return {"decks": decks, "info": info, "warnings": warnings, "conflicts": conflicts, "skipped": skipped}


def load_index_lessons(path="index.json"):
    """Lessons currently published (works for index v7 and v8)."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        idx = json.load(f)
    lessons = list(idx.get("lessons", []))
    for u in idx.get("units", []) or []:
        lessons += u.get("lessons", []) if isinstance(u, dict) else []
    out, seen = [], set()
    for l in lessons:
        if isinstance(l, dict) and l.get("id") and l["id"] not in seen:
            seen.add(l["id"])
            out.append(l)
    return out


def build_plan(order, index_lessons, place_before, retired=()):
    """Every lesson: from decks, plus published lessons that have no deck (except retired ones)."""
    plan = {}
    for k in order:
        u, s, b = split_key(k)
        plan[lesson_id(k)] = {"deck": k, "id": lesson_id(k), "file": lesson_file(k), "unit": u, "session": s,
                              "old": lesson_file(k) if os.path.exists(os.path.join("lessons", lesson_file(k))) else None}
    for l in index_lessons:
        m = re.fullmatch(r"A1-L(\d+)-(\d+)(b?)", l["id"])
        if not m or l["id"] in plan or l["id"] in retired:
            continue
        k = f"L{m[1]}-{m[2]}{m[3]}"
        plan[l["id"]] = {"deck": None, "id": l["id"], "file": l.get("file") or lesson_file(k),
                         "unit": int(m[1]), "session": int(m[2]), "old": l.get("file")}
    keys = {f"L{p['unit']}-{p['session']}{'b' if p['id'].endswith('b') else ''}": p for p in plan.values()}
    return [keys[k] for k in course_order(list(keys), place_before)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*", help="extra folders to scan after IT/ and process/")
    ap.add_argument("--work", default=os.path.join("pipeline", "work"), help="work dir (default pipeline/work)")
    ap.add_argument("--dry-run", action="store_true", help="report only, write nothing")
    a = ap.parse_args()
    if not os.path.isdir("IT") and not os.path.isdir("process"):
        sys.exit("run this from the repo root (IT/ and process/ not found)")

    config = load_config()
    folders = DEFAULT_FOLDERS + [os.path.normpath(f) for f in a.folders if os.path.normpath(f) not in DEFAULT_FOLDERS]
    r = scan(folders, config)
    order = course_order(list(r["decks"]), config.get("place_before", {}))

    for rel, why in r["skipped"]:
        print(f"SKIPPED: {rel}: {why}")
    for line in r["info"]:
        print(line)
    for line in r["warnings"]:
        print("WARNING: " + line)
    for line in r["conflicts"]:
        print(line)
    print(f"{len(order)} decks in course order: {' '.join(order)}")

    if a.dry_run:
        return 2 if r["conflicts"] else (1 if r["warnings"] else 0)
    os.makedirs(a.work, exist_ok=True)
    with open(os.path.join(a.work, "decks.tsv"), "w", encoding="utf-8") as f:
        for k in order:
            f.write(f"{k}\t{r['decks'][k][1]}\n")
    with open(os.path.join(a.work, "order.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(order) + "\n")
    plan = build_plan(order, load_index_lessons(), config.get("place_before", {}), config.get("retired_lessons", {}))
    with open(os.path.join(a.work, "lessons_plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"wrote {a.work}/decks.tsv, {a.work}/order.txt, {a.work}/lessons_plan.json ({len(plan)} lessons)")
    return 2 if r["conflicts"] else (1 if r["warnings"] else 0)


if __name__ == "__main__":
    sys.exit(main())
