#!/usr/bin/env python3
"""Merge the vocabulary of all deck notes into vocabulary candidates with stable ids.

Run from the repo root:
    python3 pipeline/scripts/build_vocab_candidates.py [--work pipeline/work] [--chunks 10]

Reads   WORK/order.txt, WORK/notes/{KEY}.json
        WORK/vocab_in/candidates.json   (previous run, if any)
        WORK/vocab/chunk*.json          (translated entries, if any)
Writes  WORK/vocab_in/candidates.json   every candidate, in course order of first appearance
        WORK/vocab_in/chunkNN.json      candidates that still need translating

One candidate per (lemma slug, part of speech). Its "lessons" list is in course order; the
first lesson is where the word is introduced (the flashcard goes there).

Flashcard ids are w_{slug} (slug = lower case, accents removed, non-letters -> "_"). If the
same slug exists with two parts of speech, the newer one gets w_{slug}_{pos[:4]}.

ID STABILITY (the important part):
  * FIRST RUN (no candidates.json and no translated chunks): ids are assigned from scratch
    and all candidates are split into --chunks input chunks (chunk01..chunkNN).
  * EVERY LATER RUN (incremental): an id that exists in candidates.json or in a translated
    chunk is never changed and never reused. Only words not seen before get new ids, and only
    they go into ONE new input chunk, numbered after the highest existing chunk. Existing
    chunks are not rewritten. Candidates whose word no longer appears in any deck are kept
    with "lessons": [] (their flashcard drops out, the id stays reserved).
  * --fresh forces a first-run rebuild. Never use it once the dataset is published: it can
    rename ids, and the app tracks learning progress by flashcard id.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys
import unicodedata

POSMAP = {'proper noun': 'proper_noun', 'noun phrase': 'expression', 'adverb phrase': 'expression',
          'verb phrase': 'expression', 'adjective phrase': 'expression', 'greeting': 'expression',
          'interjection': 'interjection', 'adjective/adverb': 'adjective',
          'demonstrative adjective': 'adjective', 'participle': 'adjective'}


def lid(k):
    m = re.match(r'L(\d+)-(\d+)(b?)$', k)
    return f"A1-L{m[1]}-{m[2]}{m[3]}"


def slug(s):
    s = unicodedata.normalize('NFKD', s.lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[’']", '', s)
    s = re.sub(r'[^a-z0-9]+', '_', s).strip('_')
    return s


def chunk_no(path):
    m = re.search(r'chunk(\d+)\.json$', path)
    return int(m[1]) if m else 0


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def dump(obj, path):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write('\n')


def collect(work, order):
    """Merge notes vocabulary -> ordered dict (slug, pos) -> entry (without id)."""
    ent = {}
    missing = []
    for k in order:
        p = os.path.join(work, 'notes', k + '.json')
        if not os.path.exists(p):
            missing.append(k)
            continue
        d = load(p)
        for v in d.get('vocabulary', []):
            it = (v.get('it') or '').strip()
            if not it or not slug(it):
                continue
            pos = POSMAP.get(v.get('pos'), v.get('pos') or 'expression')
            key = (slug(it), pos)
            e = ent.get(key)
            if not e:
                e = ent[key] = {'it': it, 'pos': pos, 'article': v.get('article'), 'gender': v.get('gender'),
                                'plural': v.get('plural'), 'glosses': [], 'topics': [], 'lessons': []}
            for f in ('article', 'gender', 'plural'):
                if not e.get(f) and v.get(f):
                    e[f] = v[f]
            g = v.get('gloss_en')
            if g and g not in e['glosses']:
                e['glosses'].append(g)
            t = v.get('topic')
            if t and t not in e['topics'] and len(e['topics']) < 4:
                e['topics'].append(t)
            L = lid(k)
            if L not in e['lessons']:
                e['lessons'].append(L)
    return ent, missing


def fresh_ids(ent):
    byslug = collections.defaultdict(list)
    for (s, _), e in ent.items():
        byslug[s].append(e)
    for s, es in byslug.items():
        for e in es:
            e['id'] = 'w_' + s if len(es) == 1 else 'w_' + s + '_' + e['pos'][:4]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', default=os.path.join('pipeline', 'work'))
    ap.add_argument('--chunks', type=int, default=10, help='number of input chunks on a first run (default 10)')
    ap.add_argument('--fresh', action='store_true', help='first-run rebuild; may rename ids (see above)')
    a = ap.parse_args()
    work = a.work
    with open(os.path.join(work, 'order.txt'), encoding='utf-8') as f:
        order = f.read().split()
    vin = os.path.join(work, 'vocab_in')
    vout = os.path.join(work, 'vocab')
    os.makedirs(vin, exist_ok=True)
    cand_path = os.path.join(vin, 'candidates.json')

    ent, missing = collect(work, order)
    if missing:
        print('WARNING: no notes yet for: ' + ' '.join(missing) + ' (their words are not included)')

    translated = {}  # id -> translated entry
    for p in sorted(glob.glob(os.path.join(vout, 'chunk*.json'))):
        for e in load(p):
            translated[e['id']] = e
    old = load(cand_path) if os.path.exists(cand_path) else []

    first_run = a.fresh or (not old and not translated)
    if first_run:
        if a.fresh and (old or translated):
            print('WARNING: --fresh on an existing dataset: ids may change. Check the id diff before publishing.')
        fresh_ids(ent)
        lst = list(ent.values())
        ids = [e['id'] for e in lst]
        dup = [i for i, c in collections.Counter(ids).items() if c > 1]
        if dup:
            sys.exit(f'duplicate ids: {dup}')
        dump(lst, cand_path)
        n = max(1, a.chunks)
        size = -(-len(lst) // n) if lst else 0
        for i in range(n):
            ch = lst[i * size:(i + 1) * size]
            if not ch:
                continue
            dump(ch, os.path.join(vin, f'chunk{i + 1:02d}.json'))
            print(f'chunk{i + 1:02d}: {len(ch)} words, {ch[0]["lessons"][0]} .. {ch[-1]["lessons"][0]}')
        print(f'{len(lst)} candidates -> {cand_path}')
        return 0

    # ---- incremental: keep every known id ----
    taken = set(translated)
    by_key, by_term = {}, {}
    for e in old:
        taken.add(e['id'])
        by_key.setdefault((slug(e['it']), e['pos']), e['id'])
    for e in translated.values():  # a re-spelled word may match a translated (corrected) term
        by_term.setdefault((slug(e.get('term') or ''), e.get('pos')), e['id'])

    used = set()
    for key, e in ent.items():  # pass 1: words already known by their candidate spelling
        if key in by_key:
            e['id'] = by_key[key]
            used.add(e['id'])
    new = []
    for key, e in ent.items():  # pass 2: the rest
        if 'id' in e:
            continue
        if key in by_term and by_term[key] not in used:
            e['id'] = by_term[key]
            used.add(e['id'])
            continue
        s, pos = key
        for cand in ['w_' + s, 'w_' + s + '_' + pos[:4]] + [f'w_{s}_{pos[:4]}_{n}' for n in range(2, 100)]:
            if cand not in taken:
                e['id'] = cand
                break
        taken.add(e['id'])
        used.add(e['id'])
        new.append(e)

    lst = list(ent.values())
    seen = {e['id'] for e in lst}
    orphans = []
    for e in old:  # keep ids of words that disappeared, with no lessons
        if e['id'] not in seen:
            o = dict(e, lessons=[])
            lst.append(o)
            seen.add(e['id'])
            orphans.append(e['id'])
    ids = [e['id'] for e in lst]
    dup = [i for i, c in collections.Counter(ids).items() if c > 1]
    if dup:
        sys.exit(f'duplicate ids (two words resolved to one id; fix the notes spelling): {dup}')
    dump(lst, cand_path)

    pending = set()
    for p in glob.glob(os.path.join(vin, 'chunk*.json')):
        if not os.path.exists(os.path.join(vout, os.path.basename(p))):
            pending |= {e['id'] for e in load(p)}
    need = [e for e in lst if e['id'] not in translated and e['id'] not in pending and e['lessons']]
    print(f'{len(lst)} candidates ({len(new)} new words, {len(orphans)} no longer in any deck) -> {cand_path}')
    if orphans:
        print('no longer in any deck (flashcard drops out, id kept): ' + ' '.join(orphans))
    if pending:
        print(f'{len(pending)} words are already waiting in untranslated input chunks')
    if need:
        nums = [chunk_no(p) for p in glob.glob(os.path.join(vin, 'chunk*.json')) + glob.glob(os.path.join(vout, 'chunk*.json'))]
        name = f'chunk{max(nums + [0]) + 1:02d}.json'
        dump(need, os.path.join(vin, name))
        print(f'{len(need)} words need translating -> {os.path.join(vin, name)}')
        print('  ' + ', '.join(f"{e['id']} ({e['lessons'][0]})" for e in need[:40]) + (' ...' if len(need) > 40 else ''))
    else:
        print('nothing new to translate')
    return 0


if __name__ == '__main__':
    sys.exit(main())
