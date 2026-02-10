# Architecture Overview

## 1. Purpose of This Document

This is the architectural source of truth for the Telegram Learning Bot project.

- **Audience**: AI coding assistants, new developers, future maintainers
- **Does**: describe system structure, data flows, stability zones, and where to find rules
- **Does NOT**: define coding rules (see Section 8 → `AI*.md` files)
- **Does NOT**: duplicate content from README.md, INSTALLATION.md, or docs/

Keep this document updated when adding new components or changing architecture.

---

## 2. High-Level System Overview

**Project type**: Personal pet project — Telegram bot for learning via LLM-generated quizzes
**Status**: Phase 4 complete (Core + DB + Bot + Scheduling). Phase 5 (Analytics) optional.

### Tech Stack

| Layer          | Technology                          | Version  |
|----------------|-------------------------------------|----------|
| Runtime        | Python                              | 3.11+    |
| Bot Framework  | python-telegram-bot                 | 22.5     |
| Database       | SQLAlchemy ORM + SQLite             | 2.0.44   |
| Migrations     | Alembic                             | 1.14.0   |
| LLM API        | OpenRouter (via httpx)              | —        |
| Scheduler      | APScheduler                         | 3.10.4   |
| Logging        | Loguru                              | 0.7.2    |
| Config         | YAML + .env                         | —        |
| Deployment     | Docker / systemd / launchd          | —        |

### Architecture Pattern

```
Telegram API ──(polling)──► LearningBot (src/bot.py)
                              ├── Commands Handler
                              ├── Callbacks Handler
                              ├── Quiz / Settings Handlers
                              ▼
                           Repository (src/database/)
                           SQLAlchemy ORM + SQLite
                              │
                    ┌─────────┴──────────┐
                    ▼                    ▼
             QuestionGenerator    QuestionScheduler
             (src/services/)      (APScheduler cron)
                    │
                    ▼
               LLMService
             (OpenRouter API)
```

---

## 3. Repository Structure

```
learn-telegram-bot/
├── main.py                    # Entry point — async bootstrap
├── src/
│   ├── bot.py                 # LearningBot class, handler registration
│   ├── core/
│   │   └── startup.py         # StartupValidator — config & env checks
│   ├── handlers/
│   │   ├── commands.py        # /start, /help, /topics, /stats, /cancel
│   │   ├── callbacks.py       # Inline button handlers (topic, answer, reset)
│   │   ├── quiz.py            # Next question flow
│   │   └── settings.py        # /settings and batch size callbacks
│   ├── services/
│   │   ├── llm_service.py     # OpenRouter API client (httpx)
│   │   ├── question_generator.py  # 4 generation modes
│   │   ├── example_parser.py  # JSON example file loader
│   │   ├── scheduler.py       # APScheduler cron jobs
│   │   ├── analytics_service.py   # Question quality tracking
│   │   └── validator.py       # Example file JSON schema validation
│   ├── database/
│   │   ├── models.py          # 8 SQLAlchemy models
│   │   └── repository.py      # All DB access (Repository pattern)
│   └── utils/
│       ├── config_loader.py   # YAML config loading
│       ├── difficulty.py      # Difficulty level management
│       ├── exceptions.py      # Custom exception hierarchy
│       └── logger.py          # Loguru setup
├── config/
│   ├── topics.yaml            # Topic definitions (synced to DB)
│   ├── prompts.yaml           # LLM prompt templates
│   ├── difficulty_levels.yaml # Difficulty criteria
│   └── examples/*.json        # Example question files
├── alembic/                   # Database migrations
│   └── versions/              # 3 migration files
├── scripts/                   # CLI tools (seed, generate, manage, diagnose)
├── tests/                     # pytest test suite
├── deployment/                # systemd, launchd, Docker configs
├── docs/                      # Feature docs, API reference, chat history
│   └── chats/                 # Previous AI implementation conversations
├── AI.md                      # Global AI coding rules (PEP8, typing, etc.)
├── AI_BOT.md                  # Bot layer rules (handlers, sessions, callbacks)
├── AI_DB.md                   # Database rules (models, repository, spaced rep)
├── AI_LLM.md                  # LLM rules (generation, prompts, examples)
└── CLAUDE.md                  # AI behavioral contract
```

### Critical Paths

| What                  | Where                              |
|-----------------------|------------------------------------|
| Entry point           | `main.py` → `main_async()`        |
| Handler registration  | `src/bot.py` → `_register_handlers()` |
| DB models             | `src/database/models.py`           |
| All DB queries        | `src/database/repository.py`       |
| Topic config          | `config/topics.yaml`               |
| LLM prompts           | `config/prompts.yaml`              |
| Environment vars      | `.env` (see `.env.example`)        |

---

## 4. Core Components

### 4.1 Bot Layer (`src/bot.py`, `src/handlers/`)

- `LearningBot` — single global instance, holds repository, config, services
- Handlers are async functions registered via `python-telegram-bot` framework
- In-memory session management for active quizzes (not persisted)
- Answer choices shuffled at display time to prevent position bias
- See `AI_BOT.md` for detailed patterns

### 4.2 Database Layer (`src/database/`)

- 8 SQLAlchemy models with relationships and composite indexes
- Repository pattern — single class for all CRUD operations
- Spaced repetition: mastery at 2+ consecutive correct, exponential intervals
- SQLite for storage (path via `DATABASE_URL` env var)
- See `AI_DB.md` for model list and algorithm rules

### 4.3 Services / Jobs (`src/services/`)

- `LLMService` — async OpenRouter client via httpx
- `QuestionGenerator` — 4 modes: standard, augment, template, hybrid
- `QuestionScheduler` — APScheduler cron jobs for background generation
- `ExampleParser` — loads/validates JSON example files
- `AnalyticsService` — question quality scoring
- `ExampleValidator` — JSON schema validation on startup
- See `AI_LLM.md` for generation rules and prompt system

### 4.4 External Integrations

| Integration    | Protocol     | Purpose                    | Required |
|----------------|-------------|----------------------------|----------|
| Telegram API   | HTTPS/polling| Bot commands & callbacks   | Yes      |
| OpenRouter API | HTTPS/REST   | LLM question generation    | No*      |

*Bot runs without OpenRouter — quizzes work with existing DB questions.

---

## 5. Data Flow & Runtime Model

### Quiz Session Flow

```
User: /topics
  │
  ▼
[topics_command] ──► Repository.get_all_topics()
  │                         │
  ▼                         ▼
Show topic buttons    ◄── Topic list
  │
  ▼ user taps topic
[topic_selection_callback]
  │
  ▼
bot.create_session(user_id, topic_id)
  │  ├─ check UserSettings.questions_per_batch
  │  ├─ fallback to Topic.config['questions_per_batch']
  │  └─ calculate unseen_target from UNSEEN_QUESTIONS_RATIO
  ▼
[_show_next_question]
  │
  ▼
Repository.get_next_question()
  │  ├─ unseen quota not met? → random unseen
  │  ├─ due for review? → random due
  │  ├─ not mastered? → random non-mastered
  │  └─ all mastered? → None (topic finished)
  ▼
_shuffle_choices() → display question with shuffled A/B/C/D
  │
  ▼ user taps answer
[answer_callback]
  │  ├─ map displayed letter → original via answer_mapping
  │  ├─ Repository.update_progress() (spaced repetition)
  │  └─ show result + explanation
  ▼
[next] → loop back to _show_next_question
  │       or end session at questions_per_batch limit
```

### Question Generation Flow

```
Trigger: cron schedule OR manual script
  │
  ▼
QuestionScheduler.generate_questions_job()
  │
  ▼
For each active topic (skip type=manual):
  │
  ▼
QuestionGenerator.generate_questions(topic_id, count)
  │  ├─ load topic config from ConfigLoader
  │  ├─ determine mode (standard/augment/template/hybrid)
  │  ├─ load examples if needed (ExampleParser)
  │  ├─ build prompt from config/prompts.yaml
  │  └─ call LLMService.generate_questions()
  ▼
Duplicate check (exact + fuzzy)
  │
  ▼
Repository.create_question() → saved to DB
```

### Configuration Loading

`.env` → `StartupValidator` validates → `ConfigLoader.load_all()` → in-memory access.
Config files: `topics.yaml`, `prompts.yaml`, `difficulty_levels.yaml`, `examples/*.json`.

---

## 6. Configuration & Environment Assumptions

### Key Environment Variables

| Variable                       | Required | Default                      | Purpose                    |
|--------------------------------|----------|------------------------------|----------------------------|
| `TELEGRAM_BOT_TOKEN`           | Yes      | —                            | Bot authentication         |
| `OPENROUTER_API_KEY`           | No*      | —                            | LLM question generation    |
| `OPENROUTER_MODEL`             | No       | `anthropic/claude-3.5-sonnet`| LLM model selection        |
| `DATABASE_URL`                 | No       | `sqlite:///learning_bot.db`  | Database connection        |
| `ENABLE_SCHEDULER`             | No       | `false`                      | Auto-generation on/off     |
| `QUESTION_GENERATION_SCHEDULE` | No       | `0 */3 * * *`               | Cron schedule              |
| `UNSEEN_QUESTIONS_RATIO`       | No       | `0.40`                       | New questions ratio in quiz|
| `LOG_LEVEL`                    | No       | `INFO`                       | Logging verbosity          |

*Required only for question generation features.

### Deployment Options

| Method   | Config File                                        | Use Case    |
|----------|----------------------------------------------------|-------------|
| Docker   | `Dockerfile` + `docker-compose.yml`                | Production  |
| systemd  | `deployment/telegram-learning-bot.service`          | Linux VPS   |
| launchd  | `deployment/com.user.telegram-learning-bot.plist`   | macOS       |
| Direct   | `python main.py`                                    | Development |

See `DEPLOYMENT.md` for details.

---

## 7. Stability Zones

| Zone | Module / Component | Notes |
|------|--------------------|-------|
| ✅ Stable | `src/database/models.py` | 8 models, schema locked via Alembic |
| ✅ Stable | `src/database/repository.py` | Core CRUD + spaced repetition |
| ✅ Stable | `src/handlers/commands.py` | 6 commands, well-tested |
| ✅ Stable | `src/handlers/callbacks.py` | Quiz flow, answer shuffling |
| ✅ Stable | `src/utils/` | Config loader, logger, exceptions |
| ✅ Stable | `config/topics.yaml` | Topic definitions |
| ✅ Stable | `config/prompts.yaml` | LLM prompt templates |
| ✅ Stable | Alembic migrations | 3 migrations, applied in production |
| 🔄 Semi-Stable | `src/bot.py` | May gain new handler registrations |
| 🔄 Semi-Stable | `src/handlers/settings.py` | May add more user preferences |
| 🔄 Semi-Stable | `src/services/question_generator.py` | Generation modes stable, prompts may evolve |
| 🔄 Semi-Stable | `src/services/scheduler.py` | Working, schedule config may change |
| ⚠️ Experimental | `src/services/analytics_service.py` | Quality scoring, not fully integrated |
| ⚠️ Experimental | `scripts/export_best_questions.py` | Depends on analytics service |
| 🔮 Planned | Phase 5: Advanced analytics | Admin commands, auto quality filtering |

### What NOT to Change Without Approval

- Spaced repetition algorithm (mastery threshold, interval logic) — `AI_DB.md`
- Answer shuffling mechanism — `AI_BOT.md`
- Callback data prefix format — `AI_BOT.md`
- Question data structure (choice_a..d, correct_answer) — `AI_DB.md`
- Repository pattern (all DB access through Repository) — `AI_DB.md`

---

## 8. AI Coding Rules and Behavioral Contracts

**This document (ARCHITECTURE.md) does NOT define coding rules.**

All AI coders MUST:
- Locate and read all relevant `AI*.md` files before making any changes
- Apply the rules from those files strictly and consistently
- Resolve conflicts conservatively or escalate as an open question

### Authoritative AI Rule Files

| File          | Scope                                              |
|---------------|----------------------------------------------------|
| `AI.md`       | Global rules: PEP8, type hints, docstrings, testing, project structure |
| `AI_BOT.md`   | Bot layer: handlers, sessions, callbacks, answer shuffling |
| `AI_DB.md`    | Database: models, repository, spaced repetition, Alembic |
| `AI_LLM.md`   | LLM: OpenRouter, generation modes, prompts, examples, scheduler |
| `CLAUDE.md`   | Behavioral contract: propose before coding, check docs/chats/ |

### Rule Precedence (Highest → Lowest)

1. Explicit instructions from the user in the current task
2. Stack-specific `AI_*.md` matching the task (e.g., `AI_DB.md` for database work)
3. Global `AI.md`
4. This `ARCHITECTURE.md` (architectural constraints only)
5. Implicit conventions inferred from codebase

### Conflict Resolution

If any rule conflicts or ambiguity is detected:
1. **STOP** — do not proceed
2. **IDENTIFY** — state which rules conflict
3. **ASK** — present options with trade-offs
4. **WAIT** — get explicit decision before coding

### Key Architectural Decisions to Preserve

- Single global bot instance pattern (`get_bot_instance()`)
- Repository as sole DB access layer (no raw sessions in handlers)
- In-memory sessions (not persisted — intentional)
- Runtime answer shuffling (not stored in DB)
- LLM service is optional (bot works without it)
- SQLite as database (no plans to migrate to PostgreSQL)

---

## 9. Quick Start for AI Assistants

### Pre-Flight Checklist

Before making ANY code changes:

1. Read `CLAUDE.md` — behavioral contract
2. Read `AI.md` — global coding rules
3. Read the relevant `AI_*.md` for your task scope
4. Check `docs/chats/` — previous implementation conversations
5. Check Section 7 above — is the component stable? experimental?
6. Propose solution and wait for approval

### Where to Find Things

| Need to...                        | Look at                              |
|-----------------------------------|--------------------------------------|
| Understand bot commands           | `src/handlers/commands.py`           |
| Add a new inline button           | `AI_BOT.md` → Callback Data Format  |
| Modify quiz logic                 | `src/handlers/callbacks.py`, `quiz.py` |
| Change DB schema                  | `AI_DB.md` → Adding New Models       |
| Add a new topic                   | `AI_LLM.md` → Adding a New Topic    |
| Configure environment             | `.env.example`                       |
| Run the bot                       | `QUICKSTART.md` or `INSTALLATION.md` |
| Deploy to production              | `DEPLOYMENT.md`                      |
| Generate questions                | `GENERATE_QUESTIONS.md`              |
| Manage existing questions         | `MANAGE_QUESTIONS.md`                |
| Previous AI conversations         | `docs/chats/`                        |
| Understand spaced repetition      | `AI_DB.md` → Spaced Repetition      |
