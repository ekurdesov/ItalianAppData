# ItalianAppData

Lesson data for the Bella Lingua app: the whole *Via del Corso A1* course (11 units, 82 lessons)
in Italian with English, Russian and Spanish translations, published as JSON.

## What's here

| Path | What it is |
|---|---|
| `index.json` | Lesson index the app reads first (schema version 8) |
| `lessons/` | One JSON file per lesson |
| `vocabulary.json`, `verbs.json`, `extra/verbs.json` | Course vocabulary and verb tables |
| `DATA_CONTRACT.md` | The JSON schema the app relies on |
| `process/`, `IT/` | Source slide PDFs (new, and already processed) |
| `pipeline/` | Scripts, specs, config and work files that build the dataset |
| `docs/` | Architecture, PRD, epics and stories (BMAD format) for running the pipeline with an AI CLI |

## Adding or replacing a lesson PDF

Drop the PDF in `process/` and follow `docs/stories/2.1.story.md`. The full flow is in
`docs/architecture.md`; the short version is in `pipeline/README.md`.

## Older notes

`AGENT_GUIDE.md`, `PROCESSING_RULES.txt`, `UPDATE_SPEC.md` and `VERB_EXTRACTION_RULES.md`
describe the first, four-lesson approach (schema v7). They are kept for history; the pipeline
in `pipeline/` and `docs/` replaces them.
