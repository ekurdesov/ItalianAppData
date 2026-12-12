# Dataset pipeline

This folder turns the class slide decks (PDFs in `IT/` and `process/`) into the dataset the
Bella Lingua app reads (`index.json`, `lessons/*.json`, `vocabulary.json`, `verbs.json`,
`extra/verbs.json`). An AI coding agent (Claude Code, Gemini CLI or similar) does the reading
and writing; the scripts here do the mechanical parts. Nothing is done by hand.

The design is in [../docs/architecture.md](../docs/architecture.md). The step-by-step work
items are the stories in [../docs/stories/](../docs/stories/). For a new or replacement PDF,
the everyday one is [story 2.1](../docs/stories/2.1.story.md).

## Requirements

- `python3` (3.9 or newer, standard library only)
- `poppler-utils`: `pdftoppm`, `pdfinfo`, `pdftotext`
- ImageMagick (v6 `convert`/`montage` or v7 `magick`)
- An AI agent that can look at images (it reads the slides from contact-sheet JPEGs)

macOS: `brew install poppler imagemagick`. Debian/Ubuntu: `sudo apt install poppler-utils imagemagick`.

All commands run from the **repo root**.

## Layout

```
pipeline/
  README.md               this file
  config/deck_config.json known source quirks: excluded files, deck order exceptions, unit titles
  scripts/
    make_deck_list.py     inventory PDFs -> work/decks.tsv, order.txt, lessons_plan.json
    find_gaps.py          missing sessions, duplicates, replacements, pipeline progress
    render.sh             one PDF -> work/img/KEY/ (slides, text layer, contact sheets)
    render_all.sh         render every deck in decks.tsv that is not rendered yet
    mark_processed.py     record the md5 of the PDF each deck's notes came from
    build_vocab_candidates.py  notes -> vocabulary candidates with stable ids
    check_content.py      validate lesson content files
    compare_release.py    working-tree dataset vs main: lessons/ids removed, breaking field changes
    assemble_dataset.py   (phase 3) work files -> lessons/, index.json, vocabulary.json, verbs.json
  specs/                  instructions the agent follows in each phase
    PHASE1_DECK_NOTES_SPEC.md
    PHASE2_VOCAB_SPEC.md
    PHASE2_LESSON_SPEC.md
  data/verbs_db.json      central verb conjugation database (used by the assembler)
  work/                   the work dir (see below)
```

### The work dir (`pipeline/work/`)

| Path | Made by | In git? |
|---|---|---|
| `decks.tsv`, `order.txt`, `lessons_plan.json` | make_deck_list.py | yes |
| `processed.tsv` | mark_processed.py | yes |
| `img/KEY/` (slides, sheets, text) | render.sh | no (regenerable, large) |
| `notes/KEY.json` | agent, phase 1 | **yes** |
| `vocab_in/candidates.json`, `vocab_in/chunkNN.json` | build_vocab_candidates.py | **yes** |
| `vocab/chunkNN.json` (translated) | agent, phase 2a | **yes** |
| `content/FILE.json` | agent, phase 2b | **yes** |
| `tmp/`, `vocab_in/tmp_*/` | agents' scratch | no |

The agent-written files must be committed: an incremental update re-assembles the whole
dataset from them and keeps flashcard ids stable by reading them. Only renders and scratch
files are ignored (`pipeline/.gitignore`). Every script takes another work dir with
`--work DIR` (render scripts: last argument).

## Quick start: one new or replacement PDF

1. Drop the PDF into `process/`, named `A1 Online L{unit}-{session}.pdf`
   (a second deck for the same session: `A1 Online L{unit}-{session} p2.pdf`).
   To replace a deck that is already in `process/`, overwrite the file with the same name.
2. Open your agent in the repo and say: **"Run story 2.1 in docs/stories/2.1.story.md for
   the new PDF."** The agent then does the steps below and stops before publishing.

What the agent runs (for reference):

```bash
python3 pipeline/scripts/make_deck_list.py          # find the new deck, write the deck list
python3 pipeline/scripts/find_gaps.py               # what is new, missing, replaced, duplicated
pipeline/scripts/render.sh "process/A1 Online L11-3.pdf" L11-3 pipeline/work
#   agent: write pipeline/work/notes/L11-3.json   (specs/PHASE1_DECK_NOTES_SPEC.md)
python3 pipeline/scripts/mark_processed.py L11-3
python3 pipeline/scripts/build_vocab_candidates.py  # only NEW words go to a new input chunk
#   agent: translate that chunk -> pipeline/work/vocab/chunkNN.json (specs/PHASE2_VOCAB_SPEC.md)
#   agent: write pipeline/work/content/a11l3.json  (specs/PHASE2_LESSON_SPEC.md)
python3 pipeline/scripts/check_content.py pipeline/work/content/a11l3.json
python3 pipeline/scripts/assemble_dataset.py        # rebuild lessons/, index.json, vocabulary.json, verbs.json
python3 pipeline/scripts/compare_release.py         # nothing removed, nothing breaking
```

Then review the diff, commit on a branch, open a pull request and merge to `main`
(story 1.7). GitHub Pages serves `main`, and the app picks up the new `index.json`.

## Full rebuild

Stories 1.1 to 1.7 in order. Phases 1, 2a and 2b can be split across several agents
(one deck, one vocabulary chunk or a batch of lessons each); the stories say how.

## First-time setup on a new machine

If `pipeline/work/notes/` is empty but the dataset was built elsewhere, copy the existing
`notes/`, `vocab_in/`, `vocab/` and `content/` folders into `pipeline/work/` first, then run
`make_deck_list.py` and `mark_processed.py --all` once to record the current PDFs.
