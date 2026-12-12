# JSON Data Contract: ItalianAppData (schema version 8)

Version 8 covers the whole course *Via del Corso A1*: 11 units, 82 lessons (one per class
session), Italian with English, Russian and Spanish translations.

**Compatibility rule.** Version 8 only adds fields. Every field and type from version 7 is
still present, so an app built for v7 keeps working. A future change that renames or removes a
field, or changes its type, must bump `index.json` `version`, because the app's decoder drops a
whole lesson when a field it expects is missing or has another type. Run
`python3 pipeline/scripts/compare_release.py --base origin/main` before every release.

## File layout

```
index.json                 master lesson index (read this first)
lessons/{file}             one JSON per lesson, all locales in one file
extra/verbs.json           standalone verb paradigms (same shape as lesson verb_tables)
vocabulary.json            NEW in v8: every course word, with the lesson where it first appears
verbs.json                 NEW in v8: every verb in the course, present + passato prossimo
flashcard_image_map.json   term -> English description, for generating flashcard images
```

Load path: `lessons/{file}`, where `file` comes from `index.json`.

## Locales

Every translated field carries `en`, `ru` and `es`, either as an object or as sibling keys.
Spanish is a full locale, exactly like English and Russian. Italian is under `it` or in the
plain field (`term`, `expected_it`, `answer_it`). `index.json` `locales` lists the translation
locales. Use English as the fallback if a locale key is ever missing.

---

## index.json

```json
{
  "version": 8,
  "generated_at": "YYYY-MM-DD",
  "locale_data_path": "lessons/{file}",
  "extra_verbs_data_path": "extra/verbs.json",
  "vocabulary_data_path": "vocabulary.json",     // NEW
  "verbs_data_path": "verbs.json",               // NEW
  "locales": ["en", "ru", "es"],                 // NEW
  "notes": "string",
  "units": [ Unit ],                             // NEW
  "lessons": [ LessonIndex ]                     // in course order
}
```

### Unit (new)

```json
{ "unit": 4,
  "title": { "it": "Un incontro", "en": "A meeting", "ru": "Встреча", "es": "Un encuentro" },
  "lessons": ["A1-L4-1", "A1-L4-2", "A1-L4-3", "A1-L4-4b", "A1-L4-4", "..."] }
```

### LessonIndex entry

```json
{
  "id":                   "A1-L4-3",
  "title":                "Un incontro",   // Italian unit title
  "level":                "A1",
  "objectives":           ["string"],      // Italian wording
  "file":                 "a4l3.json",
  "flashcard_count":      34,
  "language_rule_count":  8,
  "dialogue_count":       3,
  "verb_table_count":     15,
  "unit":                 4,               // NEW
  "session":              3,               // NEW
  "order":                25,              // NEW: 1-based position in the course
  "phrase_count":         18,              // NEW
  "exercise_count":       7,               // NEW
  "scenario_count":       2,               // NEW
  "has_source_deck":      true,            // NEW: false for lessons written without slides
  "is_new":               false            // NEW: true if the lesson was not in the previous release
}
```

### Lesson ids

`A1-L{unit}-{session}`, file `a{unit}l{session}.json`. Two sessions have a second slide deck and
get a `b` suffix: `A1-L4-4b` (`a4l4b.json`, taught before `A1-L4-4`) and `A1-L10-4b`
(`a10l4b.json`, taught after `A1-L10-4`). Sort lessons by `order` or by the `lessons` array,
never by id.

---

## Lesson file (`lessons/*.json`)

```json
{
  "lesson_info":            LessonInfo,
  "language_rules":         [LanguageRule],
  "flashcards":             [Flashcard],
  "classroom_instructions": [ClassroomInstruction],
  "dialogues":              [Dialogue],
  "verb_tables":            [VerbTable],
  "phrases":                [Phrase],                 // NEW
  "exercises":              [Exercise],               // NEW
  "conversation_scenarios": [ConversationScenario],   // NEW
  "review_vocabulary":      ["w_..."]                 // NEW: ids of earlier words used again here
}
```

### LessonInfo

```json
{
  "id":    "A1-L9-4",
  "title": "Al ristorante",
  "level": "A1",
  "unit": 9, "session": 4, "order": 66,                                      // NEW
  "unit_title": { "it": "Al ristorante", "en": "At the restaurant",
                  "ru": "В ресторане", "es": "En el restaurante" },          // NEW
  "objectives": { "it": ["string"], "en": ["string"], "ru": ["string"], "es": ["string"] },
  "source": { "deck": "L9-4", "note": null }                                 // NEW: deck null = no slides
}
```

### LanguageRule

```json
{
  "id":          "A1-L9-4-R01",                                    // NEW, stable
  "category":    { "en": "Grammar", "ru": "Грамматика", "es": "Gramática" },
  "rule":        { "en": "string", "ru": "string", "es": "string" },
  "description": { "en": "string", "ru": "string", "es": "string" },
  "conjugations": { "io": "...", "tu": "...", "lui/lei/Lei": "...",
                    "noi": "...", "voi": "...", "loro": "..." },   // optional
  "table": { "headers": ["string"], "rows": [["string"]] },        // NEW, optional
  "examples": [ { "it": "string", "en": "string", "ru": "string", "es": "string",
                  "context": "string" } ]                          // context optional
}
```

`conjugations` appears on verb-pattern rules whose table lists the six persons. `table` is any
small grid; its cells are Italian unless the header says otherwise.

### Flashcard

```json
{
  "id":       "w_cameriere",                          // NEW, stable across releases
  "term":     "il cameriere",                         // Italian; nouns carry their article
  "en": "waiter", "ru": "официант", "es": "camarero", // may hold 2-3 meanings separated by ", " or "; "
  "type":     { "en": "noun", "ru": "существительное", "es": "sustantivo" },
  "lemma":    "cameriere",                            // NEW: without article
  "pos":      "noun",                                 // NEW, see list below
  "article":  "il",                                   // NEW, nouns only ("il/la" for both genders)
  "gender":   "m",                                    // NEW: m, f, mf or null
  "plural":   "camerieri",                            // NEW, nouns only, may be null
  "category": "food_drink",                           // NEW: topic slug
  "example":  { "it": "string", "en": "string", "ru": "string", "es": "string" }, // NEW
  "note":     "string",                               // NEW, optional (English)
  "image":    "string"                                // optional, filename in images/flashcards/
}
```

`pos` values: noun, proper_noun, verb, adjective, adverb, expression, numeral, interjection,
preposition, pronoun, conjunction. `type` is the same thing as a localized label
(expression is labeled "phrase").

A lesson's flashcards are the words that **first** appear in that lesson, in course order.
Words met again later are listed by id in `review_vocabulary`; look them up in
`vocabulary.json`.

### ClassroomInstruction

```json
{ "it": "Completa con le preposizioni.", "en": "string", "ru": "string", "es": "string" }
```

### Dialogue

All dialogues are original, written for this app rather than copied from the textbook.

```json
{
  "id":       "D-A1L9-4-01",
  "title":    "string",
  "register": "informal | formal | neutral",
  "speakers": [ { "id": "A", "name": "Paolo", "gender": "male | female | unknown" } ], // NEW
  "context":  { "en": "string", "ru": "string", "es": "string" },
  "turns":    [ { "speaker": "A", "it": "string", "en": "string", "ru": "string", "es": "string" } ],
  "practice_prompts": [
    { "cue": { "en": "string", "ru": "string", "es": "string" },
      "expected_it": "string",
      "accepted_it": ["string"] }   // NEW: every acceptable answer, expected_it included
  ]
}
```

`turns[].speaker` matches a `speakers[].id`; use `gender` to pick a voice.

### Phrase (new)

```json
{ "id": "A1-L9-4-P01", "it": "string",
  "en": "string", "ru": "string", "es": "string",
  "function": { "en": "recommending a dish", "ru": "string", "es": "string" },
  "register": "informal | formal | neutral" }
```

### Exercise (new)

```json
{ "id": "E-A1L10-1-01",
  "type": "fill_blank | multiple_choice | match | translate_to_it | reorder | answer_question",
  "instruction": { "it": "string", "en": "string", "ru": "string", "es": "string" },
  "skill": "grammar | vocabulary | communication | ...",
  "items": [ Item ] }
```

| type | item fields |
|---|---|
| `fill_blank` | `prompt_it` (one `___`), `answer_it`, `accepted_it` |
| `multiple_choice` | `prompt_it`, `options` (Italian), `answer_it` |
| `match` | `left`, `right` (Italian) |
| `translate_to_it` | `prompt` {en, ru, es}, `answer_it`, `accepted_it` |
| `reorder` | `words` (shuffled), `answer_it` |
| `answer_question` | `prompt_it`, `answer_it` (a model answer), `accepted_it` |

### ConversationScenario (new)

A role-play for the voice or chat tutor. The AI plays `ai_role`; the learner plays `learner_role`.

```json
{ "id": "S-A1L9-4-01",
  "title":   { "it": "string", "en": "string", "ru": "string", "es": "string" },
  "register": "formal | informal",
  "setting": { "en": "string", "ru": "string", "es": "string" },
  "ai_role": { "name": "Giorgio", "gender": "male",
               "description": { "en": "string", "ru": "string", "es": "string" } },
  "learner_role": { "en": "string", "ru": "string", "es": "string" },
  "goals": [ { "en": "string", "ru": "string", "es": "string" } ],
  "target_vocabulary": ["primo", "secondo", "il conto"],
  "target_structures": ["Che cosa mi consiglia?", "Vorrei..."],
  "opening_it": "string",
  "hints_it": ["string"] }
```

Scenarios, dialogues and exercises only use grammar taught up to that lesson. The passato
prossimo appears from unit 11.

### VerbTable

```json
{
  "infinitive":  "andare",
  "translation": { "en": "to go", "ru": "идти, ехать", "es": "ir" },
  "forms": { "io": "vado", "tu": "vai", "lui/lei/Lei": "va",
             "noi": "andiamo", "voi": "andate", "loro": "vanno" },
  "reflexive":   false,                                   // NEW
  "irregular":   true,                                    // NEW: irregular in the present
  "passato_prossimo": {                                   // NEW, optional; in lesson files from unit 11
    "auxiliary": "essere", "participle": "andato",
    "forms": { "io": "sono andato/a", "tu": "sei andato/a", "lui/lei/Lei": "è andato/a",
               "noi": "siamo andati/e", "voi": "siete andati/e", "loro": "sono andati/e" } },
  "note": "string"                                        // NEW, optional (English)
}
```

Reflexive verbs include the pronoun (`"io": "mi alzo"`). Impersonal weather verbs fill only
`lui/lei/Lei`; the other persons are `""`.

---

## vocabulary.json (new)

Array of every word and phrase in the course, ordered by the lesson where it first appears.

```json
{ "id": "w_pacchetto", "term": "pacchetto", "display": "il pacchetto",
  "pos": "noun", "article": "il", "gender": "m", "plural": "pacchetti",
  "en": "string", "ru": "string", "es": "string",
  "example": { "it": "string", "en": "string", "ru": "string", "es": "string" },
  "category": "other",
  "flashcard": true,            // false for duplicates, brand names and headings
  "first_lesson": "A1-L1-3",
  "lessons": ["A1-L1-3", "A1-L1-5"],
  "note": "string" }            // optional
```

## verbs.json (new)

Array of every verb in the course: the VerbTable shape with `passato_prossimo` always present,
plus `lessons` (the ids of lessons whose `verb_tables` include it).

## extra/verbs.json

Array of VerbTable objects, with `passato_prossimo`.

---

## Optionality

| Field | Required |
|---|---|
| `flashcards[].image`, `flashcards[].note` | optional |
| `language_rules[].conjugations`, `language_rules[].table` | optional |
| `language_rules[].examples[].context` | optional |
| `dialogues`, `verb_tables`, `phrases`, `exercises`, `conversation_scenarios`, `review_vocabulary` | always present, may be `[]` |
| `dialogues[].practice_prompts` | optional |
| `verb_tables[].passato_prossimo`, `verb_tables[].note` | optional |
| `flashcards[].article`, `gender`, `plural` | may be `null` |

## Changes from version 7

- 56 new lessons (units 4 to 11, plus `A1-L4-4b` and `A1-L10-4b`); 82 lessons in all.
- `A1-L1-2` was removed. Its source PDF was a copy of the unit 2 session 3 deck, so it
  duplicated `A1-L2-3`. It comes back when the real L1-2 deck is processed.
- The 26 earlier lessons were rewritten from the slides in the same pass. Spanish was added
  everywhere. Lesson ids are unchanged. Dialogue ids that were kept still name the same
  conversation. Dialogues that were copied from the textbook or used grammar from later units
  were replaced, and their old ids are not reused, so numbering can have gaps.
- Flashcards now have stable `id`s and sit in the lesson where each word first appears, so
  many words moved between lessons compared with v7.

## Building

Generated by `python3 pipeline/scripts/assemble_dataset.py`; see `docs/architecture.md`.
Do not edit `lessons/`, `index.json`, `vocabulary.json` or `verbs.json` by hand: fix the
pipeline work files and assemble again.
