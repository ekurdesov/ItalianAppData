#!/usr/bin/env python3
"""Assemble the published dataset (schema v8) from the pipeline work files.

Run from the repo root:
    python3 pipeline/scripts/assemble_dataset.py [--work pipeline/work] [--out .] [--check-only]

Reads
    WORK/lessons_plan.json        lessons in course order (make_deck_list.py)
    WORK/content/{file}           one lesson content file per lesson (PHASE2_LESSON_SPEC)
    WORK/vocab/chunk*.json        translated vocabulary (PHASE2_VOCAB_SPEC)
    WORK/vocab_in/candidates.json where each word was seen (build_vocab_candidates.py)
    pipeline/data/verbs_db.json   verb conjugations and translations
    pipeline/config/deck_config.json  unit titles, retired lessons

Writes (into OUT, the repo root by default)
    lessons/{file}                one file per lesson, every v7 field kept, v8 fields added
    index.json                    version 8
    vocabulary.json               every course word, with the lesson where it first appears
    verbs.json                    every verb in the course (present + passato prossimo)
    extra/verbs.json              the standalone verb paradigms the app already reads
    flashcard_image_map.json      term -> English description, for image generation

Flashcards: a lesson's flashcards are the words that first appear in that lesson (by course
order), taken from the vocabulary. Ids are the vocabulary ids (w_slug) and never change.
Lessons with no source deck (deck null) keep the words of their published file that match
the vocabulary and are not introduced earlier.

Exit code 0 when validation passes, 1 otherwise.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
import unicodedata

PERSONS = ["io", "tu", "lui/lei/Lei", "noi", "voi", "loro"]
LOCALES = ["en", "ru", "es"]
TYPE_LABELS = {
    "noun": ("noun", "существительное", "sustantivo"),
    "proper_noun": ("proper noun", "имя собственное", "nombre propio"),
    "verb": ("verb", "глагол", "verbo"),
    "adjective": ("adjective", "прилагательное", "adjetivo"),
    "adverb": ("adverb", "наречие", "adverbio"),
    "expression": ("phrase", "выражение", "expresión"),
    "numeral": ("number", "числительное", "numeral"),
    "interjection": ("interjection", "междометие", "interjección"),
    "preposition": ("preposition", "предлог", "preposición"),
    "pronoun": ("pronoun", "местоимение", "pronombre"),
    "conjunction": ("conjunction", "союз", "conjunción"),
}
UNIT_TITLES = {  # en, ru, es; Italian comes from deck_config.json
    1: ("Nice to meet you!", "Приятно познакомиться!", "¡Encantado!"),
    2: ("Carla's class", "Класс Карлы", "La clase de Carla"),
    3: ("The neighbours", "Соседи", "Los vecinos"),
    4: ("A meeting", "Встреча", "Un encuentro"),
    5: ("An invitation", "Приглашение", "Una invitación"),
    6: ("The interview", "Собеседование", "La entrevista"),
    7: ("At the travel agency", "В турагентстве", "En la agencia de viajes"),
    8: ("At the wedding", "На свадьбе", "En la boda"),
    9: ("At the restaurant", "В ресторане", "En el restaurante"),
    10: ("Going shopping", "За покупками", "De compras"),
    11: ("Getting around town", "По городу", "Por la ciudad"),
}


def slug(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump(obj, path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def display_term(v):
    """Flashcard term as the v7 files show it: nouns with their article ('il caffè', "l'acqua")."""
    t, a = v["term"], v.get("article")
    if v["pos"] != "noun" or not a or t.lower().startswith(a.lower() + " ") or t.lower().startswith(a.lower() + "'"):
        return t
    return a + t if a.endswith("'") else f"{a} {t}"


def flashcard(v):
    labels = TYPE_LABELS.get(v["pos"], ("other", "другое", "otro"))
    card = {
        "id": v["id"],
        "term": display_term(v),
        "en": v["en"], "ru": v["ru"], "es": v["es"],
        "type": dict(zip(LOCALES, labels)),
        "lemma": v["term"],
        "pos": v["pos"],
        "article": v.get("article"),
        "gender": v.get("gender"),
        "plural": v.get("plural"),
        "category": v.get("category"),
        "example": v.get("example"),
    }
    if v.get("note"):
        card["note"] = v["note"]
    return card


def conjugations_from_table(rule):
    """v7 'conjugations' for verb-pattern rules: derived from a table whose rows are the six persons."""
    t = rule.get("table") or {}
    rows = t.get("rows") or []
    if len(rows) != 6 or any(len(r) < 2 for r in rows):
        return None
    norm = [re.sub(r"[^a-z/]", "", r[0].lower().replace(",", "/").replace(" ", "")) for r in rows]
    want = [{"io"}, {"tu"}, {"lui/lei/lei", "lui/lei", "lei/lui", "lui/lei/lei/", "lui/lei/leI"}, {"noi"}, {"voi"}, {"loro"}]
    if not (norm[0] == "io" and norm[1] == "tu" and norm[2].startswith("lui") and norm[3] == "noi"
            and norm[4] == "voi" and norm[5] == "loro"):
        return None
    return {p: rows[i][1] for i, p in enumerate(PERSONS)}


def with_conjugations(rules):
    out = []
    for r in rules:
        r = dict(r)
        if "conjugations" not in r:
            c = conjugations_from_table(r)
            if c:
                r["conjugations"] = c
        out.append(r)
    return out


def verb_table(v, with_past):
    t = {"infinitive": v["infinitive"], "translation": v["translation"],
         "forms": {p: v["forms"][p] for p in PERSONS},
         "reflexive": v.get("reflexive", False), "irregular": v.get("irregular", False)}
    if with_past and v.get("passato_prossimo"):
        t["passato_prossimo"] = v["passato_prossimo"]
    if v.get("note"):
        t["note"] = v["note"]
    return t


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", default="pipeline/work")
    ap.add_argument("--out", default=".")
    ap.add_argument("--verbs-db", default="pipeline/data/verbs_db.json")
    ap.add_argument("--config", default="pipeline/config/deck_config.json")
    ap.add_argument("--check-only", action="store_true", help="validate without writing")
    ap.add_argument("--past-from-unit", type=int, default=11,
                    help="include passato prossimo in lesson verb tables from this unit on (default 11)")
    a = ap.parse_args()
    W, O = a.work, a.out
    errors, warnings = [], []

    config = load(a.config)
    plan = load(os.path.join(W, "lessons_plan.json"))
    order = {p["id"]: i for i, p in enumerate(plan)}

    # ---- vocabulary
    vocab = []
    for f in sorted(glob.glob(os.path.join(W, "vocab", "chunk*.json"))):
        vocab += load(f)
    cand = {c["id"]: c for c in load(os.path.join(W, "vocab_in", "candidates.json"))}
    by_id = {}
    for v in vocab:
        if v["id"] in by_id:
            errors.append(f"vocabulary: duplicate id {v['id']}")
        by_id[v["id"]] = v
        for k in ("en", "ru", "es"):
            if not isinstance(v.get(k), str) or not v[k].strip():
                errors.append(f"vocabulary {v['id']}: empty {k}")
        if v["pos"] not in TYPE_LABELS:
            errors.append(f"vocabulary {v['id']}: unknown pos {v['pos']}")
    for cid in cand:
        if cid not in by_id:
            errors.append(f"vocabulary: candidate {cid} was not translated")
    first = {}
    for vid, v in by_id.items():
        seen = [l for l in cand.get(vid, {}).get("lessons", []) if l in order]
        v["_lessons"] = sorted(seen, key=order.get)
        if seen:
            first[vid] = v["_lessons"][0]
    # lessons with no deck: claim their published words that the vocabulary knows
    term_index = {}
    for vid, v in by_id.items():
        term_index.setdefault(slug(v["term"]), vid)
        term_index.setdefault(slug(display_term(v)), vid)
    unmatched_nodeck = {}
    for p in plan:
        if p["deck"] or not p.get("old"):
            continue
        old_path = os.path.join(O, "lessons", p["old"])
        if not os.path.exists(old_path):
            continue
        for c in load(old_path).get("flashcards", []):
            t = c["term"]
            tries = [t, re.sub(r"^(il|lo|la|i|gli|le|l')\s*", "", t), t.split(" / ")[0], re.sub(r"/\w+", "", t)]
            vid = next((term_index[slug(x)] for x in tries if slug(x) in term_index), None)
            if not vid:
                unmatched_nodeck.setdefault(p["id"], []).append(t)
                continue
            if vid not in first or order[first[vid]] > order[p["id"]]:
                first[vid] = p["id"]
            if p["id"] not in by_id[vid]["_lessons"]:
                by_id[vid]["_lessons"] = sorted(by_id[vid]["_lessons"] + [p["id"]], key=order.get)

    # ---- verbs
    vdb = {v["infinitive"]: v for v in load(a.verbs_db)}
    for v in vdb.values():
        if set(v["forms"]) != set(PERSONS):
            errors.append(f"verbs_db {v['infinitive']}: forms must be exactly {PERSONS}")

    # ---- lessons
    unit_it = {int(k): t for k, t in config.get("units", {}).items()}
    index_lessons, out_lessons = [], {}
    old_index = {}
    if os.path.exists(os.path.join(O, "index.json")):
        old_index = {l["id"]: l for l in load(os.path.join(O, "index.json")).get("lessons", [])}
    for p in plan:
        cpath = os.path.join(W, "content", p["file"])
        if not os.path.exists(cpath):
            errors.append(f"{p['id']}: missing content file {cpath}")
            continue
        c = load(cpath)
        info = dict(c["lesson_info"])
        if info.get("id") != p["id"]:
            errors.append(f"{p['file']}: lesson_info.id {info.get('id')} != {p['id']}")
        info["unit"], info["session"] = p["unit"], p["session"]
        info["order"] = order[p["id"]] + 1
        info["source"] = {"deck": p["deck"],
                          "note": None if p["deck"] else "No slide deck for this session; written from the earlier published lesson."}
        cards = [flashcard(by_id[vid]) for vid in by_id
                 if first.get(vid) == p["id"] and by_id[vid].get("flashcard", True)]
        tables = []
        for inf in c.get("verbs", []):
            key = inf.strip().lower()
            if key not in vdb:
                errors.append(f"{p['id']}: verb '{inf}' is missing from {a.verbs_db}")
                continue
            tables.append(verb_table(vdb[key], p["unit"] >= a.past_from_unit))
        lesson = {
            "lesson_info": info,
            "language_rules": with_conjugations(c["language_rules"]),
            "flashcards": cards,
            "classroom_instructions": c["classroom_instructions"],
            "dialogues": c["dialogues"],
            "verb_tables": tables,
            "phrases": c.get("phrases", []),
            "exercises": c.get("exercises", []),
            "conversation_scenarios": c.get("conversation_scenarios", []),
            "review_vocabulary": [vid for vid in by_id
                                  if p["id"] in by_id[vid]["_lessons"] and first.get(vid) != p["id"]
                                  and by_id[vid].get("flashcard", True)],
        }
        out_lessons[p["file"]] = lesson
        old = old_index.get(p["id"], {})
        index_lessons.append({
            "id": p["id"],
            "title": info.get("title") or unit_it.get(p["unit"], ""),
            "level": info.get("level", "A1"),
            "objectives": info["objectives"]["it"],
            "file": p["file"],
            "flashcard_count": len(cards),
            "language_rule_count": len(lesson["language_rules"]),
            "dialogue_count": len(lesson["dialogues"]),
            "verb_table_count": len(tables),
            "unit": p["unit"],
            "session": p["session"],
            "order": info["order"],
            "phrase_count": len(lesson["phrases"]),
            "exercise_count": len(lesson["exercises"]),
            "scenario_count": len(lesson["conversation_scenarios"]),
            "has_source_deck": bool(p["deck"]),
            "is_new": not old,
        })
        # ---- per-lesson validation
        ids = set()
        for sect, key in (("language_rules", "id"), ("dialogues", "id"), ("phrases", "id"),
                          ("exercises", "id"), ("conversation_scenarios", "id")):
            for item in lesson[sect]:
                if item.get(key) in ids:
                    errors.append(f"{p['id']}: duplicate id {item.get(key)}")
                ids.add(item.get(key))
        for d in lesson["dialogues"]:
            if not d.get("speakers"):
                errors.append(f"{p['id']} {d['id']}: no speakers")
            for pr in d.get("practice_prompts", []):
                if pr.get("expected_it") and pr["expected_it"] not in pr.get("accepted_it", []):
                    errors.append(f"{p['id']} {d['id']}: expected_it not in accepted_it")
        for loc in LOCALES + ["it"]:
            if len(info["objectives"].get(loc, [])) != len(info["objectives"]["it"]):
                errors.append(f"{p['id']}: objectives.{loc} length differs from it")
        old_dlg = set()
        if p.get("old") and os.path.exists(os.path.join(O, "lessons", p["old"])):
            old_dlg = {d["id"] for d in load(os.path.join(O, "lessons", p["old"])).get("dialogues", [])}
        dropped = old_dlg - {d["id"] for d in lesson["dialogues"]}
        if dropped:
            warnings.append(f"{p['id']}: dialogue ids no longer present: {', '.join(sorted(dropped))}")

    # ---- whole-dataset checks
    flash_total = sum(len(l["flashcards"]) for l in out_lessons.values())
    never_seen = [vid for vid in by_id if vid not in first]
    if never_seen:
        warnings.append(f"{len(never_seen)} vocabulary entries are not tied to any lesson: {', '.join(never_seen[:10])}")
    for lid, terms in unmatched_nodeck.items():
        warnings.append(f"{lid} (no deck): {len(terms)} published flashcards not in the vocabulary were dropped: "
                        + ", ".join(terms[:15]) + (" ..." if len(terms) > 15 else ""))
    retired = [lid for lid in old_index if lid not in order]
    for lid in retired:
        warnings.append(f"{lid}: published before, not in this build "
                        f"({config.get('retired_lessons', {}).get(lid, 'not in lessons_plan.json')})")

    # ---- vocabulary.json, verbs.json
    vocabulary = []
    for vid, v in by_id.items():
        e = {k: v.get(k) for k in ("id", "term", "pos", "article", "gender", "plural", "en", "ru", "es",
                                   "example", "category", "flashcard")}
        e["display"] = display_term(v)
        e["first_lesson"] = first.get(vid)
        e["lessons"] = v["_lessons"]
        if v.get("note"):
            e["note"] = v["note"]
        vocabulary.append(e)
    vocabulary.sort(key=lambda e: (order.get(e["first_lesson"], 10 ** 6), e["id"]))
    verbs_out = []
    used = {}
    for p in plan:
        for t in out_lessons.get(p["file"], {}).get("verb_tables", []):
            used.setdefault(t["infinitive"], []).append(p["id"])
    for inf in sorted(vdb):
        v = dict(vdb[inf])
        v["lessons"] = used.get(inf, [])
        verbs_out.append(v)

    today = datetime.date.today().isoformat()
    units = []
    for p in plan:
        if not units or units[-1]["unit"] != p["unit"]:
            en, ru, es = UNIT_TITLES.get(p["unit"], ("", "", ""))
            units.append({"unit": p["unit"], "title": {"it": unit_it.get(p["unit"], ""), "en": en, "ru": ru, "es": es},
                          "lessons": []})
        units[-1]["lessons"].append(p["id"])
    index = {
        "version": 8,
        "generated_at": today,
        "locale_data_path": "lessons/{file}",
        "extra_verbs_data_path": "extra/verbs.json",
        "vocabulary_data_path": "vocabulary.json",
        "verbs_data_path": "verbs.json",
        "locales": ["en", "ru", "es"],
        "notes": ("Lesson files live under lessons/. Each file contains all locales: use the locale key "
                  "(en, ru or es) to read translated fields; Italian is under 'it' or in the plain field. "
                  "Version 8 adds fields only (see DATA_CONTRACT.md). Standalone verb paradigms live in "
                  "extra/verbs.json; the full course vocabulary and verb list are in vocabulary.json and verbs.json."),
        "units": units,
        "lessons": index_lessons,
    }

    # extra/verbs.json: same verbs as before, refreshed from the database
    extra_path = os.path.join(O, "extra", "verbs.json")
    extra = []
    if os.path.exists(extra_path):
        for t in load(extra_path):
            v = vdb.get(t["infinitive"].strip().lower())
            extra.append(verb_table(v, True) if v else t)

    # image map: keep existing descriptions, add new terms
    img_path = os.path.join(O, "flashcard_image_map.json")
    img_old = load(img_path) if os.path.exists(img_path) else {}
    img = {}
    for l in out_lessons.values():
        for c in l["flashcards"]:
            prev = img_old.get(c["term"])
            img[c["term"]] = prev if isinstance(prev, str) and prev else c["en"]
    img = dict(sorted(img.items()))

    print(f"lessons: {len(out_lessons)}  flashcards: {flash_total}  vocabulary: {len(vocabulary)}  "
          f"verbs: {len(verbs_out)}  units: {len(units)}")
    for w in warnings:
        print("WARNING", w)
    for e in errors:
        print("ERROR", e)
    if errors:
        print(f"{len(errors)} error(s); nothing written.")
        return 1
    if a.check_only:
        return 0
    for f, l in out_lessons.items():
        dump(l, os.path.join(O, "lessons", f))
    for lid in retired:
        f = old_index[lid].get("file")
        if f and f not in out_lessons and os.path.exists(os.path.join(O, "lessons", f)):
            os.remove(os.path.join(O, "lessons", f))
            print(f"removed lessons/{f} ({lid})")
    dump(index, os.path.join(O, "index.json"))
    dump(vocabulary, os.path.join(O, "vocabulary.json"))
    dump(verbs_out, os.path.join(O, "verbs.json"))
    if extra:
        dump(extra, extra_path)
    dump(img, img_path)
    print("written.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
