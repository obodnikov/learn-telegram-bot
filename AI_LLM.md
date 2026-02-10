# AI Rules: LLM Integration & Question Generation

Rules for `src/services/llm_service.py`, `src/services/question_generator.py`,
`src/services/example_parser.py`, and `config/prompts.yaml`.

---

## OpenRouter API

- API client: `httpx` (async) — NOT the `openai` Python SDK
- Base URL: `https://openrouter.ai/api/v1`
- Model configured via `OPENROUTER_MODEL` env var (default: `anthropic/claude-3.5-sonnet`)
- API key via `OPENROUTER_API_KEY` env var
- Timeout: 60 seconds
- LLM service is optional — bot runs without it (no generation, quizzes still work with existing questions)

## Generation Modes

| Mode       | Description                                    | Example Source |
|------------|------------------------------------------------|----------------|
| `standard` | Pure LLM generation, no examples               | None           |
| `augment`  | LLM creates similar questions inspired by examples | Example file |
| `template` | LLM follows exact structure, changes content   | Example file   |
| `hybrid`   | Mix of file examples + LLM-generated questions | Example file   |

- Mode is configured per-topic in `config/topics.yaml` under `examples.mode`
- `use_ratio` (hybrid mode): fraction of questions taken from example file (e.g., 0.4 = 40%)

## Prompt System

- Prompt templates live in `config/prompts.yaml`
- Templates are parameterized with topic config values (language, difficulty, context)
- `QuestionGenerator._build_prompt()` assembles the final prompt
- Never hardcode prompts in Python code — always use templates

## Duplicate Prevention

Two layers of duplicate detection:

1. **Exact match**: `Repository.question_exists()` — checks `question_text` equality
2. **Fuzzy match**: `Repository.check_duplicate_question_fuzzy()` — uses `SequenceMatcher`
   with configurable threshold (default: 0.85)

- Enhanced generation mode (`--enhanced` flag) adds retry logic for duplicates
- `get_recent_questions()` provides context to LLM to avoid generating similar questions
- Example tracking: system tracks which example questions are already in DB,
  only uses unused examples in hybrid mode

## Example Files

- Location: `config/examples/*.json`
- Validated by `ExampleValidator` on startup (unless `SKIP_EXAMPLE_VALIDATION=true`)

### Example File Structure

```json
{
  "meta": {
    "topic": "topic_id",
    "target_language": "Hungarian",
    "native_language": "Russian",
    "difficulty": "intermediate",
    "total_questions": 5,
    "created_by": "human"
  },
  "questions": [
    {
      "question": "Question text",
      "choices": { "A": "...", "B": "...", "C": "...", "D": "..." },
      "correct": "B",
      "explanation": "Bilingual explanation",
      "difficulty": "intermediate",
      "tags": ["tag1", "tag2"]
    }
  ]
}
```

- Note: example file format (`choices` dict, `correct` key) differs from DB format
  (`choice_a`..`choice_d`, `correct_answer`). `ExampleParser` handles conversion.

## Scheduler

- `QuestionScheduler` in `src/services/scheduler.py` uses APScheduler (AsyncIOScheduler)
- Cron-based: configured via `QUESTION_GENERATION_SCHEDULE` env var
- Disabled by default (`ENABLE_SCHEDULER=false`)
- Generates `QUESTIONS_PER_RUN` questions per active topic per run
- Manual generation: `python scripts/generate_questions.py`

## Topic Types

| Type       | Generation | Description                          |
|------------|------------|--------------------------------------|
| `language` | LLM        | Vocabulary, grammar, phrases         |
| `history`  | LLM        | Historical facts, dates, events      |
| `manual`   | Import only| User-curated questions, no LLM       |

- Manual topics skip LLM generation — questions imported via `manage_questions.py import`
- Generation scripts detect `type: manual` and skip those topics automatically

## Adding a New Topic

1. Add topic definition to `config/topics.yaml`
2. Optionally create example file in `config/examples/`
3. Run `python scripts/sync_topics.py` to sync to DB
4. Generate questions: `python scripts/generate_questions.py --count 10`
5. For manual topics: `python scripts/manage_questions.py import --file <file> --topic <id>`
