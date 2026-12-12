#!/usr/bin/env python3
"""Validate lesson content files (phase 2b: WORK/content/a{u}l{s}.json).

Usage (from the repo root):
    python3 pipeline/scripts/check_content.py pipeline/work/content/a9l4.json [more files]
    python3 pipeline/scripts/check_content.py pipeline/work/content/      # every file in it

Prints every error and a count per file; exit code 1 if any file has errors.
Checks: lesson id format, objectives in it/en/ru/es of equal length, ids of rules (R01..),
phrases (P01..), dialogues (D-A1L9-4-01..), exercises (E-..), scenarios (S-..), all
translations present (en, ru, es, plus it where required), speakers with gender, practice
prompts with accepted_it containing expected_it, exercise item shapes, and that the file
does NOT contain flashcards or verb_tables (the assembler adds those).
"""
import json, re, sys

L4 = ("en", "ru", "es")
errs = []


def err(path, msg):
    errs.append(f"{path}: {msg}")


def tr(obj, path, need_it=False):
    if not isinstance(obj, dict):
        return err(path, "must be an object with en/ru/es")
    for k in L4 + (("it",) if need_it else ()):
        v = obj.get(k)
        if not isinstance(v, str) or not v.strip():
            err(path, f"missing or empty '{k}'")


def main(fn):
    errs.clear()
    try:
        d = json.load(open(fn, encoding="utf-8"))
    except Exception as e:
        print(f"JSON error: {e}")
        return 1
    li = d.get("lesson_info", {})
    lid = li.get("id", "")
    m = re.fullmatch(r"A1-L(\d+)-(\d+b?)", lid)
    if not m:
        err("lesson_info.id", f"bad id {lid!r}")
        tag = "X"
    else:
        tag = f"A1L{m[1]}-{m[2]}"
    for k in ("title", "level", "unit", "session", "unit_title", "objectives"):
        if k not in li:
            err("lesson_info", f"missing {k}")
    if "unit_title" in li:
        tr(li["unit_title"], "lesson_info.unit_title", True)
    ob = li.get("objectives", {})
    lens = {k: len(ob.get(k, [])) for k in ("it",) + L4}
    if len(set(lens.values())) != 1 or lens["it"] == 0:
        err("lesson_info.objectives", f"it/en/ru/es lists must be same non-zero length: {lens}")
    ids = set()

    def uid(i, path, pat):
        if not isinstance(i, str) or not re.fullmatch(pat, i):
            err(path, f"bad id {i!r}, expected pattern {pat}")
        if i in ids:
            err(path, f"duplicate id {i}")
        ids.add(i)

    for n, r in enumerate(d.get("language_rules", [])):
        p = f"language_rules[{n}]"
        uid(r.get("id"), p, re.escape(lid) + r"-R\d\d")
        for k in ("category", "rule", "description"):
            tr(r.get(k), f"{p}.{k}")
        if "table" in r:
            t = r["table"]
            if not isinstance(t.get("headers"), list) or not isinstance(t.get("rows"), list):
                err(p + ".table", "needs headers list and rows list")
        for j, e in enumerate(r.get("examples", [])):
            tr(e, f"{p}.examples[{j}]", True)
        if not r.get("examples"):
            err(p, "no examples")
    if not (3 <= len(d.get("language_rules", [])) <= 10):
        err("language_rules", "expected 4-8 rules")
    for n, ph in enumerate(d.get("phrases", [])):
        p = f"phrases[{n}]"
        uid(ph.get("id"), p, re.escape(lid) + r"-P\d\d")
        tr(ph, p, True)
        tr(ph.get("function"), p + ".function")
        if ph.get("register") not in ("formal", "informal", "neutral"):
            err(p, "register must be formal/informal/neutral")
    for n, c in enumerate(d.get("classroom_instructions", [])):
        tr(c, f"classroom_instructions[{n}]", True)
    if not d.get("dialogues"):
        err("dialogues", "need 2-3 dialogues")
    for n, dl in enumerate(d.get("dialogues", [])):
        p = f"dialogues[{n}]"
        uid(dl.get("id"), p, r"D-A1L\d+-\d+b?-\d\d")
        if not dl.get("id", "").startswith(f"D-{tag}-"):
            err(p, f"dialogue id must start with D-{tag}-")
        if dl.get("register") not in ("formal", "informal", "neutral"):
            err(p, "register must be formal/informal/neutral")
        if not isinstance(dl.get("title"), str):
            err(p, "title must be an Italian string")
        tr(dl.get("context"), p + ".context")
        sp = {s.get("id"): s for s in dl.get("speakers", [])}
        if not sp:
            err(p, "missing speakers")
        for s in sp.values():
            if s.get("gender") not in ("male", "female", "unknown") or not s.get("name"):
                err(p + ".speakers", f"speaker needs name and gender male/female/unknown: {s}")
        if len(dl.get("turns", [])) < 6:
            err(p, "fewer than 6 turns")
        for j, t in enumerate(dl.get("turns", [])):
            tr(t, f"{p}.turns[{j}]", True)
            if t.get("speaker") not in sp:
                err(f"{p}.turns[{j}]", f"speaker {t.get('speaker')!r} not in speakers")
        for j, pp in enumerate(dl.get("practice_prompts", [])):
            q = f"{p}.practice_prompts[{j}]"
            tr(pp.get("cue"), q + ".cue")
            acc = pp.get("accepted_it")
            if not isinstance(pp.get("expected_it"), str) or not isinstance(acc, list) or not acc:
                err(q, "needs expected_it and non-empty accepted_it")
            elif pp["expected_it"] not in acc:
                err(q, "accepted_it must include expected_it")
    types = {"fill_blank", "multiple_choice", "match", "translate_to_it", "reorder", "answer_question"}
    if not (3 <= len(d.get("exercises", [])) <= 8):
        err("exercises", "expected 4-7 exercises")
    for n, ex in enumerate(d.get("exercises", [])):
        p = f"exercises[{n}]"
        uid(ex.get("id"), p, re.escape("E-" + tag) + r"-\d\d")
        ty = ex.get("type")
        if ty not in types:
            err(p, f"bad type {ty!r}")
        tr(ex.get("instruction"), p + ".instruction", True)
        items = ex.get("items", [])
        if len(items) < 4:
            err(p, "fewer than 4 items")
        for j, it in enumerate(items):
            q = f"{p}.items[{j}]"
            if ty == "match":
                if not it.get("left") or not it.get("right"):
                    err(q, "match item needs left and right")
                continue
            if not isinstance(it.get("answer_it"), str) or not it["answer_it"].strip():
                err(q, "missing answer_it")
            if ty == "fill_blank":
                if "___" not in it.get("prompt_it", ""):
                    err(q, "prompt_it must contain ___")
            if ty in ("fill_blank", "translate_to_it", "answer_question"):
                acc = it.get("accepted_it")
                if not isinstance(acc, list) or not acc:
                    err(q, "missing accepted_it")
                elif ty != "answer_question" and it.get("answer_it") not in acc:
                    err(q, "accepted_it must include answer_it")
            if ty == "multiple_choice":
                if it.get("answer_it") not in it.get("options", []):
                    err(q, "answer_it must be one of options")
            if ty == "translate_to_it":
                tr(it.get("prompt"), q + ".prompt")
            if ty == "reorder":
                if not it.get("words"):
                    err(q, "missing words")
            if ty == "answer_question" and not it.get("prompt_it"):
                err(q, "missing prompt_it")
    if not d.get("conversation_scenarios"):
        err("conversation_scenarios", "need 1-3 scenarios")
    for n, sc in enumerate(d.get("conversation_scenarios", [])):
        p = f"conversation_scenarios[{n}]"
        uid(sc.get("id"), p, re.escape("S-" + tag) + r"-\d\d")
        tr(sc.get("title"), p + ".title", True)
        tr(sc.get("setting"), p + ".setting")
        tr(sc.get("learner_role"), p + ".learner_role")
        ar = sc.get("ai_role", {})
        if not ar.get("name") or ar.get("gender") not in ("male", "female", "unknown"):
            err(p + ".ai_role", "needs name and gender")
        tr(ar.get("description"), p + ".ai_role.description")
        if sc.get("register") not in ("formal", "informal", "neutral"):
            err(p, "register must be formal/informal/neutral")
        for j, g in enumerate(sc.get("goals", [])):
            tr(g, f"{p}.goals[{j}]")
        for k in ("target_vocabulary", "target_structures", "hints_it"):
            if not isinstance(sc.get(k), list) or not sc.get(k):
                err(p, f"{k} must be a non-empty list")
        if not sc.get("opening_it"):
            err(p, "missing opening_it")
    if not isinstance(d.get("verbs"), list):
        err("verbs", "must be a list of infinitives")
    for k in ("flashcards", "verb_tables"):
        if k in d:
            err(k, "do not write this section; the build script adds it")
    for e in errs:
        print(e)
    print(f"{fn}: {len(errs)} error(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    import os
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    files = []
    for a in sys.argv[1:]:
        if os.path.isdir(a):
            files += sorted(os.path.join(a, f) for f in os.listdir(a) if f.endswith(".json"))
        else:
            files.append(a)
    rc = 0
    for f in files:
        rc |= main(f)
    sys.exit(rc)
