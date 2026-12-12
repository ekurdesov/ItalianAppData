# Docs: where to start

This repo is the dataset for the Bella Lingua app (Italian for Spanish, Russian and English
speakers). The lesson data is made from the class slide decks by an AI agent following
these docs, in the BMAD layout (Winston, the architect, owns the architecture).

## I have a new or corrected PDF

1. Put it in `process/`, named `A1 Online L{unit}-{session}.pdf` (for example
   `A1 Online L11-3.pdf`). To replace a deck, use the same name as the old one.
2. Open your agent (Claude Code, Gemini CLI, or BMAD's dev agent) in the repo root and say:

   > Run story 2.1 (docs/stories/2.1.story.md) for the new PDF `process/A1 Online L11-3.pdf`.

3. The agent renders the slides, reads them, translates the new words, writes the lesson,
   rebuilds the dataset, checks that nothing breaks, and opens a pull request. You review
   and merge; GitHub Pages then serves it to the app.

## Everything else

| Document | What it is |
|---|---|
| [architecture.md](architecture.md) | How the pipeline works: data flow, deck keys and ids, phases, languages, copyright, id stability, validation, publishing, incremental updates, Firebase note |
| [prd.md](prd.md) | Goals, users, functional and non-functional requirements |
| [epics/epic-1-dataset-pipeline.md](epics/epic-1-dataset-pipeline.md) | The list of stories |
| [stories/](stories/) | 1.1 to 1.7: full rebuild, step by step. 2.1: one new or replacement PDF |
| [../pipeline/README.md](../pipeline/README.md) | Scripts, requirements, work dir, quick start |
| [../DATA_CONTRACT.md](../DATA_CONTRACT.md) | JSON schema the app reads |
| [security/secrets-scan.md](security/secrets-scan.md) | Secrets scan of this repo (none found) and what to do if one is ever added |

Requirements on your machine: python3, poppler-utils, ImageMagick, and an AI agent that can
look at images. The Firebase CLI is not needed (see architecture.md, "Firebase CLI").
