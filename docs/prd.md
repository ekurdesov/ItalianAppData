# PRD: Bella Lingua dataset pipeline

Status: approved for dataset version 8. Architecture: [architecture.md](architecture.md).
Epic: [epic-1-dataset-pipeline.md](epics/epic-1-dataset-pipeline.md).

## 1. Goals

1. Turn every "Via del Corso A1" class slide deck (PDF) into app-ready lesson data in Italian,
   English, Russian and Spanish, with no hand editing of JSON.
2. Make adding a new deck, or replacing one, a single request to an AI agent
   ("run story 2.1"), done in one sitting on the owner's machine.
3. Never break the app: ids stay stable, fields are never removed or retyped, and every
   release is validated before it reaches `main`.
4. Keep the dataset free of copied textbook dialogues and exercises.

## 2. Users

- **Owner / maintainer** (developer of Bella Lingua): drops PDFs into `process/`, asks the
  agent to run a story, reviews the pull request, merges.
- **AI dev agent** (Claude Code, Gemini CLI or another): follows the stories and specs, runs
  the scripts, looks at slides, writes notes, translations and lesson content.
- **App learners** (Spanish, Russian and English speakers learning Italian, level A1):
  consume the result through the app; never see the pipeline.

## 3. Functional requirements

- FR1. Inventory: list every deck in `IT/` and `process/`, derive deck keys from file names,
  put them in course order, detect byte-identical duplicates, mislabelled copies and
  replacement files, and report missing sessions per unit.
- FR2. Render: turn a deck into slide images, contact sheets with page numbers, and the
  per-page text layer.
- FR3. Deck notes: for each deck, record what the session teaches (objectives, vocabulary
  with article/gender/plural, phrases, grammar, verbs drilled, classroom instructions,
  activities, listening/reading summaries, pronunciation, culture, corrections) by looking
  at the slides.
- FR4. Vocabulary: merge all decks' vocabulary into one entry per lemma and part of speech
  with a stable id, translate into en/ru/es with an original example sentence, and mark which
  entries become flashcards. Only new words are translated on later runs.
- FR5. Lesson content: per session, write rules, phrases, classroom instructions, original
  dialogues with speakers and accepted answer variants, original exercises, AI conversation
  scenarios and the verbs taught, in 4 languages.
- FR6. Assembly: build `lessons/*.json`, `index.json` (version 8, locales, units),
  `vocabulary.json`, `verbs.json`, keep `extra/verbs.json`, regenerate
  `flashcard_image_map.json`; flashcards go to the lesson where a word first appears; verb
  tables come from a central verb database.
- FR7. Validation: content validator per lesson, dataset validation after assembly, and a
  release comparison against `main` (removed lessons/ids, breaking field changes).
- FR8. Incremental update: process one new or replacement deck end to end without changing
  any other lesson's ids or content, except flashcards that move to an earlier first lesson.
- FR9. Publish: branch, pull request with a release summary, merge to `main`; GitHub Pages
  serves the dataset.

## 4. Non-functional requirements

- NFR1. Tool-neutral: stories and specs work with any AI coding agent that can run shell
  commands and look at images. No vendor-specific steps are required.
- NFR2. Local and simple: python3 (standard library), poppler-utils and ImageMagick only.
  No network calls in the scripts. Runs on macOS and Linux.
- NFR3. Id stability: lesson, flashcard (`w_{slug}`), dialogue, rule, phrase, exercise and
  scenario ids are never renamed or reused once published.
- NFR4. Backward compatibility: no field is renamed, removed or changes type; breaking
  changes need an `index.json` version bump and an app release first.
- NFR5. Copyright: no textbook dialogues, readings or exercise items are copied; no personal
  details of real students.
- NFR6. Quality: natural Italian at A1 level for the unit; natural Russian and Spanish;
  consistent terminology across the course.
- NFR7. Repeatable and resumable: every step writes files to the work dir; a step can be
  rerun or continued by another agent; parallel agents never write the same file.
- NFR8. Reviewable: every release is a pull request whose description summarises lessons
  and ids added, changed and removed.

## 5. Out of scope

- Hosting changes (GitHub Pages stays; Firebase Hosting is an option only if hosting moves).
- Generating flashcard images (the image map is produced; images are made elsewhere).
- App code changes.
