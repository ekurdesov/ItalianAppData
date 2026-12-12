# Architecture: Bella Lingua dataset pipeline

Owner: Winston (BMAD architect). Status: current for dataset version 8.
Related: [prd.md](prd.md), [epic 1](epics/epic-1-dataset-pipeline.md), [stories](stories/),
[pipeline/README.md](../pipeline/README.md), [DATA_CONTRACT.md](../DATA_CONTRACT.md).

## 1. System overview

Bella Lingua is a Kotlin Multiplatform app in which speakers of Spanish, Russian and English
learn Italian. Its course content is not compiled into the app. The app downloads a JSON
dataset from this repository's GitHub Pages site (built from `main`):

- `index.json`: dataset version, locales, units and the lesson list with counts
- `lessons/{file}`: one file per lesson, all languages in one file
- `vocabulary.json`, `verbs.json`: course-wide vocabulary and verb tables (version 8)
- `extra/verbs.json`: standalone extra verb paradigms
- `flashcard_image_map.json`: flashcard term -> image prompt/file, for image generation

The source material is the course "Via del Corso A1" (11 units). The teacher's slide decks
are PDFs, one per class session. The pipeline turns those decks into the dataset. Reading
slides, extracting what they teach, translating and writing original exercises is done by
an AI coding agent following written specs; everything mechanical (inventory, rendering,
id assignment, validation, assembly) is done by scripts in `pipeline/scripts/`.

Nobody edits lesson JSON by hand.

## 2. Data flow

```mermaid
flowchart TD
    A["PDF decks<br/>IT/ and process/"] --> B["make_deck_list.py<br/>find_gaps.py"]
    B -->|work/decks.tsv, order.txt,<br/>lessons_plan.json| C["render.sh<br/>(pdftoppm + ImageMagick)"]
    C -->|work/img/KEY/sheet-NN.jpg<br/>pages/, text/| D["Phase 1: agent looks at slides<br/>PHASE1_DECK_NOTES_SPEC"]
    D -->|work/notes/KEY.json| E["build_vocab_candidates.py<br/>(stable ids w_slug)"]
    E -->|work/vocab_in/chunkNN.json| F["Phase 2a: agent translates<br/>PHASE2_VOCAB_SPEC"]
    F -->|work/vocab/chunkNN.json| H
    D -->|work/notes/KEY.json| G["Phase 2b: agent writes lessons<br/>PHASE2_LESSON_SPEC + check_content.py"]
    G -->|work/content/FILE.json| H["Phase 3: assemble_dataset.py<br/>+ pipeline/data/verbs_db.json"]
    H -->|lessons/*.json, index.json,<br/>vocabulary.json, verbs.json,<br/>flashcard_image_map.json| I["Validation"]
    I --> J["Branch, PR, merge to main"]
    J --> K["GitHub Pages"]
    K --> L["Bella Lingua app<br/>reads index.json"]
```

## 3. Source layout

| Folder | What is in it |
|---|---|
| `IT/` | Original source decks (units 1 to 4). Treated as read-only. |
| `process/` | Newer decks (units 4 to 11) and **where every new or replacement PDF goes**. |
| `pipeline/config/deck_config.json` | Known quirks: excluded files, order exceptions, retired lessons, unit titles. |
| `pipeline/work/` | Work dir: deck list, renders (not in git), notes, vocabulary, lesson content. |
| `pipeline/data/verbs_db.json` | Central verb conjugation database used for verb tables. |
| `lessons/`, `index.json`, `vocabulary.json`, `verbs.json`, `extra/`, `flashcard_image_map.json` | The published dataset (written by the assembler, never by hand). |

**New or replacement PDFs:** drop them into `process/`, named `A1 Online L{unit}-{session}.pdf`
(for example `A1 Online L11-3.pdf`). A second deck for the same session is named
`A1 Online L{unit}-{session} p2.pdf`. To replace a deck that is in `process/`, overwrite the
file of the same name. To replace a deck that is in `IT/`, put the new file in `process/`
under the same name; the file in `process/` wins. Do not rename or delete files in `IT/` (the only exception is the optional housekeeping move at the end of story 2.1, done with `git mv` on the owner's request).

The older root files (`AGENT_GUIDE.md`, `PROCESSING_RULES.txt`, `VERB_EXTRACTION_RULES.md`,
`UPDATE_SPEC.md`, `extract_verb_tables.py`, `extract_flashcard_image_map.py`) describe the
version 7 process (English and Russian only, text extraction with pdfplumber). They are kept
for history; this document and the stories replace them.

### Known source quirks

- `IT/A1 Online L1-2.pdf` is a byte-identical copy of the L2-3 deck (same md5 as
  `IT/A1 Online L2-3 copy.pdf`). The real L1-2 deck is missing, so lesson `A1-L1-2` is retired
  (its old content came from this wrong PDF and duplicated `A1-L2-3`). The file is listed under
  `exclude` and the lesson under `retired_lessons` in `deck_config.json`; drop the real deck into
  `process/` and remove that entry to bring the lesson back.
- There are no decks for L2-5 and L2-6. Those lessons were authored from older files and
  keep their content (they have `deck: null` in `lessons_plan.json`).
- Some unit 6 decks say "Lezione 5" on the slides. The file name (deck key) is the truth.
- `A1 Online L4-4 (1).pdf` is deck L4-4b and is taught **before** L4-4
  (`place_before` in the config). `A1 Online L10-4 p2.pdf` is L10-4b, right after L10-4.
- Review decks (L3-9, L6-7, L9-9) may have no title; they use the unit title.

## 4. Deck keys and ids

| Thing | Rule | Example |
|---|---|---|
| Deck key | `L{unit}-{session}` plus `b` for a second deck of the same session | `L9-4`, `L4-4b` |
| File name -> key | `A1 Online L9-4.pdf` -> L9-4; ` copy` ignored; ` (1)`, ` p2`, ` part 2`, `b` -> second deck | `A1 Online L10-4 p2.pdf` -> L10-4b |
| Lesson id | `A1-L{unit}-{session}{b}` | `A1-L9-4`, `A1-L4-4b` |
| Lesson file | `a{unit}l{session}{b}.json` | `a9l4.json`, `a4l4b.json` |
| Course order | unit, then session, then plain before `b`; exceptions in `place_before` | ... L4-3, L4-4b, L4-4 ... |

`make_deck_list.py` applies these rules. It also md5-hashes every PDF: identical files under
one key are reported as duplicates, identical files under different keys as mislabelled
copies (needs a decision, then an `exclude` entry), and a different file for the same key in
a later folder (`process/` after `IT/`) as a replacement.

## 5. Phases

Paths are relative to the repo root; `WORK` = `pipeline/work`.

### Phase 0: inventory and gap check (story 1.1)
- In: `IT/*.pdf`, `process/*.pdf`, `pipeline/config/deck_config.json`, `index.json`
- Out: `WORK/decks.tsv`, `WORK/order.txt`, `WORK/lessons_plan.json`; a gap report
- Run: `python3 pipeline/scripts/make_deck_list.py` then `python3 pipeline/scripts/find_gaps.py`

### Phase 0b: render (story 1.2)
- In: one PDF
- Out: `WORK/img/KEY/pages/p-NN.jpg` (72 dpi), `WORK/img/KEY/text/pNN.txt` (text layer per
  page), `WORK/img/KEY/sheet-NN.jpg` (contact sheets, 2x3 slides, page number in red)
- Run: `pipeline/scripts/render.sh "<pdf>" KEY pipeline/work`, or `pipeline/scripts/render_all.sh pipeline/work`

### Phase 1: deck notes, by vision (story 1.3)
- In: the contact sheets and text layer of one deck
- Out: `WORK/notes/KEY.json`: objectives, vocabulary (with article, gender, plural), phrases,
  grammar, verbs drilled, classroom instructions, exercise patterns, communicative
  activities, listening/reading summaries, pronunciation, culture, corrections, uncertainties
- Spec: `pipeline/specs/PHASE1_DECK_NOTES_SPEC.md`. One agent per deck.
- Then: `python3 pipeline/scripts/mark_processed.py KEY` records which PDF the notes came from.

### Phase 2a: vocabulary (story 1.4)
- In: all notes
- `python3 pipeline/scripts/build_vocab_candidates.py` merges vocabulary into candidates, one
  per (lemma, part of speech), each with the list of lessons it appears in (course order) and
  a stable id. It writes `WORK/vocab_in/candidates.json` and input chunks
  `WORK/vocab_in/chunkNN.json` (10 chunks on a first run; afterwards one new chunk with only
  the new words).
- The agent translates each chunk into `WORK/vocab/chunkNN.json`: clean Italian lemma,
  article/gender/plural, en/ru/es meanings, one original example sentence in 4 languages,
  category, flashcard yes/no.
- Spec: `pipeline/specs/PHASE2_VOCAB_SPEC.md`. One agent per chunk.

### Phase 2b: lesson content (story 1.5)
- In: `WORK/notes/KEY.json`, the slides if needed, the previous content file and the
  published lesson file if they exist, `WORK/lessons_plan.json`
- Out: `WORK/content/FILE.json`: lesson info, 4 to 8 language rules, 8 to 20 phrases,
  classroom instructions, 2 or 3 original dialogues with speakers and practice prompts
  (`accepted_it` variants), 4 to 7 original exercises, 1 to 3 AI conversation scenarios,
  and the list of verbs the session teaches. No flashcards, no verb tables.
- Check: `python3 pipeline/scripts/check_content.py WORK/content/FILE.json` (0 errors).
- Spec: `pipeline/specs/PHASE2_LESSON_SPEC.md`. One agent per lesson or small batch.

### Phase 3: assembly and validation (story 1.6)
- In: `WORK/notes/`, `WORK/vocab/`, `WORK/content/`, `pipeline/data/verbs_db.json`,
  the current `extra/verbs.json`
- Run: `python3 pipeline/scripts/assemble_dataset.py`
- What it does: puts each flashcard in the lesson where its word first appears (ids
  `w_{slug}` unchanged), builds `verb_tables` from each lesson's `verbs` list using the verb
  database, writes `lessons/*.json`, `index.json` (version 8, with locales and units),
  top-level `vocabulary.json` and `verbs.json`, keeps `extra/verbs.json`, regenerates
  `flashcard_image_map.json` (keeping existing image entries), and runs validation.
  Lessons without a deck (L2-5, L2-6) keep their published content; ids in `retired_lessons` are left out and their files removed.

### Phase 4: publish (story 1.7)
Branch, commit, pull request, merge to `main`. GitHub Pages rebuilds and serves the files.

## 6. Why vision and not OCR or text extraction

The decks are presentation exports. Most of what they teach is inside images: word banks,
labelled pictures, tables, conjugation drills, menus, screenshots of exercises. The PDF text
layer (`pdftotext`) holds only part of the text, out of order, and OCR on stylised slides
gives broken words and loses the layout that carries meaning (which word labels which
picture, which column is "formale"). So the agent **looks at** the slides: six per contact
sheet, with page numbers so notes can cite pages. The text layer is still rendered and is
used only to confirm exact spelling. At 72 dpi a 40-page deck is 7 images, which keeps the
cost of an agent reading every slide low; single pages are there for zooming in.

## 7. Languages and translation rules

- Four languages: Italian (source, `it`), English (`en`), Russian (`ru`), Spanish (`es`).
  Spanish is a full language like English and Russian, not an afterthought: every
  translated object has `en`, `ru` and `es`, and the validators reject a missing one.
- Italian is the content; it is never translated away. Titles of units, listening texts
  and dialogues stay Italian.
- Translations are natural, not word for word. Spanish is neutral (understood in Spain and
  Latin America). Old (version 7) Spanish was machine translated and must be checked, never
  copied.
- Terminology is consistent across the whole course. Fixed terms:
  en Review / Listening / Reading / Grammar / Vocabulary / Speaking activity / Pronunciation;
  ru Повторение / Аудирование / Чтение / Грамматика / Лексика / Коммуникативное задание / Произношение;
  es Repaso / Comprensión auditiva / Comprensión lectora / Gramática / Vocabulario / Actividad comunicativa / Pronunciación.
  Rule categories: Grammar, Vocabulary, Pronunciation, Communication, Culture (and their ru/es
  equivalents in the lesson spec). A word already translated in `WORK/vocab/` keeps the same
  translation when it is used again.
- Level: a lesson in unit N uses grammar from units 1..N only (passato prossimo from unit 11).

## 8. Copyright

The decks reproduce textbook dialogues, readings and exercises. The dataset must not:
- Notes summarise listening and reading texts; they never transcribe them.
- Dialogues and exercises in lesson content are **original**, written for the session's
  vocabulary and grammar. Textbook dialogues, readings and exercise item lists are never
  copied. Short standard functional phrases ("Vorrei prenotare un tavolo per due.") are fine.
- No personal details of real students (names, places) from "l'italiano perfetto" slides.

## 9. Id stability

The app stores learning progress against ids, so ids are permanent:

| Id | Rule |
|---|---|
| Lesson id / file | `A1-L{u}-{s}{b}` / `a{u}l{s}{b}.json`, derived from the deck key; never renamed. |
| Flashcard id | `w_{slug}` of the Italian lemma; `w_{slug}_{pos4}` when the slug exists with another part of speech. After the first run `build_vocab_candidates.py` never changes or reuses an id; a word that disappears keeps its id with no lessons. Never run it with `--fresh` on a published dataset. |
| Dialogue id | `D-A1L{u}-{s}{b}-NN`. Redone lessons keep every old dialogue id they keep; new dialogues continue the numbering; a dropped id is never reused. |
| Rule / phrase / exercise / scenario ids | `A1-L9-4-R01`, `-P01`, `E-A1L9-4-01`, `S-A1L9-4-01`; kept when a lesson is redone, new items continue the numbering. |

## 10. Schema

The canonical field-level schema is [DATA_CONTRACT.md](../DATA_CONTRACT.md). Version 8 adds,
compared with version 7: Spanish (`es`) next to `en` and `ru` everywhere; `locales` and
`units` in `index.json`; `unit`, `session`, `unit_title` in `lesson_info`; `id` on rules;
`phrases`, `exercises`, `conversation_scenarios`; `speakers` and `accepted_it` on dialogues;
stable flashcard ids; top-level `vocabulary.json` and `verbs.json`. The lesson-content shape
the agent writes is given exactly in `pipeline/specs/PHASE2_LESSON_SPEC.md`; the assembler
adds `flashcards` and `verb_tables`. If DATA_CONTRACT.md still describes version 7, update it
together with the assembler, not by hand per lesson.

## 11. Validation and the gap check

- `check_content.py`: every content file, 0 errors (ids, 4 languages, speakers, practice
  prompts, exercise shapes, no flashcards or verb tables).
- `assemble_dataset.py` runs the dataset validation at the end (every file parses, every
  lesson in `index.json` exists, counts match the files, no duplicate ids). Its exit code
  must be 0.
- `compare_release.py`: compares the dataset in the working tree with what `main` publishes
  now. It lists lessons added and removed, flashcard ids added and removed, and every field
  that was removed or changed type (a breaking change for the app's decoder). Exit code 1
  means something breaking or removed needs a decision.
- `find_gaps.py`: sessions with no deck (and whether a lesson exists anyway), units with no
  deck, duplicates and replacements, and pipeline progress (not rendered, no notes, no
  content, PDF changed since its notes were made).
- Before publishing, the agent puts the `compare_release.py` summary in the pull request.

## 12. Publishing

- GitHub Pages is built from `main`. Merging a pull request to `main` publishes the dataset.
  The app reads `index.json` first, then `lessons/{file}` and the other files it names.
- `.gitlab-ci.yml` copies only top-level `*.json` to GitLab Pages (not `lessons/` or
  `extra/`), so the GitLab copy is not a complete dataset.
- Compatibility rules (the app's decoder drops a whole lesson when a field does not decode):
  - Never rename or remove a field, and never change a field's type.
  - New fields may be added; the app ignores fields it does not know.
  - A change that breaks these rules is a breaking change: bump `version` in `index.json`
    and ship the app change that reads it first.
  - Update `generated_at` whenever content changes.

## 13. Incremental update (the everyday path)

How to add one new deck, or replace one, without touching anything else. This is story 2.1.

1. Drop the PDF into `process/` (section 3).
2. `python3 pipeline/scripts/make_deck_list.py` and `python3 pipeline/scripts/find_gaps.py`:
   confirm the new key (or the replacement) is reported and nothing unexpected is.
3. Render it: `pipeline/scripts/render.sh "process/A1 Online L11-3.pdf" L11-3 pipeline/work`.
4. Write its notes (phase 1 spec) to `WORK/notes/L11-3.json`; for a replacement, overwrite
   the old notes. Then `python3 pipeline/scripts/mark_processed.py L11-3`.
5. `python3 pipeline/scripts/build_vocab_candidates.py`: existing ids stay; only new words go
   into one new input chunk. Translate only that chunk (phase 2a spec).
6. Write the lesson content (phase 2b spec) to `WORK/content/a11l3.json`; for a replacement,
   start from the existing content file and keep its ids. Run `check_content.py`.
7. `python3 pipeline/scripts/assemble_dataset.py` re-assembles the whole dataset. Because
   flashcards go to the lesson where a word first appears, a new deck early in the course
   can move a few flashcards from later lessons into it; their ids do not change.
8. Review the diff and publish (story 1.7).

## 14. Firebase CLI

The Firebase command-line tool cannot read PDFs or do any of this processing; the processing
is done by the AI agent following the stories. Firebase could only replace the hosting: to
serve the same JSON from Firebase Hosting you would add a `firebase.json` whose `hosting.public`
is a folder containing `index.json`, `lessons/` and `extra/` (plus the other top-level JSON)
and run `firebase deploy --only hosting`. Today the app reads GitHub Pages, so Firebase is
needed only if hosting moves; that would also need the app's base URL changed.
