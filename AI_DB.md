# AI Rules: Database & SQLAlchemy Layer

Rules for `src/database/`, Alembic migrations, and data access patterns.

---

## Repository Pattern

- ALL database access goes through `src/database/repository.py` → `Repository` class
- Never use raw SQLAlchemy sessions outside Repository
- Session management via `get_session()` context manager (auto-commit/rollback)
- Repository is instantiated once in `main.py` and passed to `LearningBot`

## Model Conventions

- All models inherit from `Base` (DeclarativeBase) in `src/database/models.py`
- Use `Mapped[]` type annotations with `mapped_column()` — not legacy Column()
- Every model must have `__repr__()` for debugging
- Timestamps: use `datetime.utcnow` as default (not `func.now()`)
- JSON fields: use `Mapped[dict]` with `mapped_column(JSON)`

### Current Models (8 total)

| Model                   | Table                      | Purpose                        |
|-------------------------|----------------------------|--------------------------------|
| `User`                  | `users`                    | Telegram user accounts         |
| `UserSettings`          | `user_settings`            | Per-user preferences           |
| `Topic`                 | `topics`                   | Learning topics                |
| `Question`              | `questions`                | Quiz questions (4 choices)     |
| `UserProgress`          | `user_progress`            | Spaced repetition tracking     |
| `QuestionAnalytics`     | `question_analytics`       | Question performance metrics   |
| `TopicHistory`          | `topic_history`            | Archived topic completions     |
| `ExampleFileValidation` | `example_file_validations` | Example file validation log    |

## Spaced Repetition Algorithm

These rules are critical — do not modify without explicit approval:

- **Mastery threshold**: `consecutive_correct >= 2` means "known/mastered"
- **Mastered questions are excluded** from quiz selection
- **Correct answer**: double interval (1h → 2h → 4h → ... max 720h / 30 days)
- **Incorrect answer**: reset `consecutive_correct` to 0, interval back to 1h
- **Response time**: rolling average (70% old + 30% new)

### Question Selection Priority

1. If unseen quota not met → random unseen question
2. Due for review (`next_review_at <= now`, not mastered) → random
3. Not mastered (`consecutive_correct < 2`) → random
4. Fallback: unseen questions (even if quota met)
5. All mastered → return None (topic finished)

- Unseen ratio configurable via `UNSEEN_QUESTIONS_RATIO` env var (default: 0.40)
- Session tracks `shown_question_ids` to prevent repeats within a session

## Alembic Migrations

- Migration files in `alembic/versions/`
- Naming convention: `YYYYMMDD_HHMM_<hash>_<description>.py`
- For fresh installs: `Repository.create_tables()` creates all tables via SQLAlchemy metadata
- For existing installs: `alembic upgrade head` applies incremental migrations
- `seed_topics.py` calls `create_tables()` — automatically picks up new models
- Always test both paths: fresh install AND upgrade from previous version

## Adding New Models

1. Define model in `src/database/models.py` (inheriting `Base`)
2. Add relationship to parent model if applicable
3. Create Alembic migration: `alembic revision --autogenerate -m "description"`
4. Add CRUD methods to `Repository`
5. Import model in `repository.py` imports section
6. Test: fresh `create_tables()` AND `alembic upgrade head`

## Question Data Structure

Questions always have this shape (DB columns match):

```
question_text  : str       — the question
choice_a       : str       — option A
choice_b       : str       — option B
choice_c       : str       — option C
choice_d       : str       — option D
correct_answer : str       — "A", "B", "C", or "D"
explanation    : str       — bilingual explanation
difficulty     : str       — "beginner", "intermediate", "advanced"
tags           : list[str] — categorization tags
source         : str       — "file", "llm", or "hybrid"
```
