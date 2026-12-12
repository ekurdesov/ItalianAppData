#!/usr/bin/env python3
"""Compare the dataset in the working tree with the one a git ref publishes (default: main).

Run from the repo root, after assemble_dataset.py and before opening the pull request:
    python3 pipeline/scripts/compare_release.py [--base main] [--markdown]

Reports:
  * index.json version and generated_at, old -> new
  * lessons added / removed (by id) and lesson files added / removed
  * flashcard ids added / removed (ids: "id" field, else the Italian "term")
  * dialogue ids removed
  * BREAKING: any JSON field path that exists in the published files but is missing in the
    new ones, or whose type changed (the app's decoder drops a whole lesson when a field it
    expects is missing or has another type). Paths are generalised: list indexes become [].
Exit code 1 if lessons, flashcard ids or dialogue ids were removed, or anything BREAKING was
found while index.json "version" did not go up. Otherwise 0.
"""
import argparse
import json
import os
import subprocess
import sys

TOP = ["index.json", "vocabulary.json", "verbs.json", "extra/verbs.json"]


def git_json(ref, path):
    try:
        out = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, check=True).stdout
    except subprocess.CalledProcessError:
        return None
    try:
        return json.loads(out.decode("utf-8"))
    except ValueError:
        return None


def git_ls(ref, folder):
    try:
        out = subprocess.run(["git", "ls-tree", "--name-only", f"{ref}:{folder}"],
                             capture_output=True, check=True, text=True).stdout
    except subprocess.CalledProcessError:
        return []
    return [l for l in out.splitlines() if l.endswith(".json")]


def disk_json(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def tname(v):
    if v is None:
        return "null"
    return {bool: "bool", int: "number", float: "number", str: "string", list: "list", dict: "object"}[type(v)]


def shape(v, path="", acc=None):
    """Map generalised path -> set of types. Dict keys that look like data (locales are fine)
    are kept as they are; list items collapse to []."""
    if acc is None:
        acc = {}
    acc.setdefault(path or "$", set()).add(tname(v))
    if isinstance(v, dict):
        for k, x in v.items():
            shape(x, f"{path}.{k}", acc)
    elif isinstance(v, list):
        for x in v:
            shape(x, f"{path}[]", acc)
    return acc


def breaking(old, new, label):
    out = []
    so, sn = shape(old), shape(new)
    for p, types in so.items():
        if p not in sn:
            out.append(f"{label}: field {p} is gone")
            continue
        nt = sn[p] - {"null"}
        ot = types - {"null"}
        if ot and (nt - ot):
            out.append(f"{label}: field {p} changed type {sorted(ot)} -> {sorted(nt)}")
    return out


def card_ids(lesson):
    return {c.get("id") or c.get("term") for c in (lesson or {}).get("flashcards", []) if isinstance(c, dict)}


def dialogue_ids(lesson):
    return {d.get("id") for d in (lesson or {}).get("dialogues", []) if isinstance(d, dict)}


def index_lessons(idx):
    if not idx:
        return {}
    ls = list(idx.get("lessons", []))
    for u in idx.get("units", []) or []:
        if isinstance(u, dict):
            ls += [l for l in u.get("lessons", []) if isinstance(l, dict)]
    return {l["id"]: l for l in ls if isinstance(l, dict) and "id" in l}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="main", help="git ref that is published now (default main)")
    ap.add_argument("--markdown", action="store_true", help="print as a markdown list for a PR description")
    a = ap.parse_args()
    if not os.path.exists("index.json"):
        sys.exit("run from the repo root")

    lines, problems, breaks = [], [], []
    oi, ni = git_json(a.base, "index.json"), disk_json("index.json")
    ov, nv = (oi or {}).get("version"), (ni or {}).get("version")
    lines.append(f"index.json version {ov} -> {nv}, generated_at {(oi or {}).get('generated_at')} -> {(ni or {}).get('generated_at')}")
    ol, nl = index_lessons(oi), index_lessons(ni)
    added, removed = sorted(set(nl) - set(ol)), sorted(set(ol) - set(nl))
    lines.append(f"lessons: {len(ol)} -> {len(nl)}; added: {' '.join(added) or 'none'}; removed: {' '.join(removed) or 'none'}")
    if removed:
        problems.append("lessons removed: " + " ".join(removed))

    ofiles, nfiles = set(git_ls(a.base, "lessons")), set(f for f in os.listdir("lessons") if f.endswith(".json")) if os.path.isdir("lessons") else set()
    if ofiles - nfiles:
        problems.append("lesson files removed: " + " ".join(sorted(ofiles - nfiles)))
    lines.append(f"lesson files: {len(ofiles)} -> {len(nfiles)}; new files: {' '.join(sorted(nfiles - ofiles)) or 'none'}")

    old_cards, new_cards, gone_dialogues, changed = set(), set(), [], []
    for f in sorted(ofiles | nfiles):
        o = git_json(a.base, f"lessons/{f}")
        n = disk_json(f"lessons/{f}")
        old_cards |= card_ids(o)
        new_cards |= card_ids(n)
        if o is not None and n is not None:
            gone = dialogue_ids(o) - dialogue_ids(n)
            if gone:
                gone_dialogues.append(f"{f}: {' '.join(sorted(gone))}")
            if o != n:
                changed.append(f)
            breaks += breaking(o, n, f"lessons/{f}")
    lines.append(f"lesson files changed: {len(changed)}")
    ca, cr = sorted(new_cards - old_cards), sorted(old_cards - new_cards)
    lines.append(f"flashcards: {len(old_cards)} -> {len(new_cards)} ids; added {len(ca)}; removed {len(cr)}")
    if cr:
        problems.append(f"flashcard ids removed ({len(cr)}): " + " ".join(map(str, cr[:50])) + (" ..." if len(cr) > 50 else ""))
    if gone_dialogues:
        problems.append("dialogue ids removed: " + "; ".join(gone_dialogues))

    for f in TOP:
        o, n = git_json(a.base, f), disk_json(f)
        if o is not None and n is None:
            problems.append(f"{f} is gone")
        elif o is not None:
            breaks += breaking(o, n, f)

    out = lines + [f"PROBLEM: {p}" for p in problems] + [f"BREAKING: {b}" for b in breaks]
    if breaks and (ov is not None and nv is not None and nv > ov):
        out.append(f"note: {len(breaks)} breaking field changes, and index version went up ({ov} -> {nv}); "
                   "make sure the app release that reads the new version ships first")
    print("\n".join(("- " + l) if a.markdown else l for l in out))
    bad = bool(problems) or (bool(breaks) and not (ov is not None and nv is not None and nv > ov))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
