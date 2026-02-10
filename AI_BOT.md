# AI Rules: Telegram Bot Layer

Rules for `src/bot.py`, `src/handlers/`, and Telegram bot interaction patterns.

---

## Bot Instance Pattern

- Single global instance via `get_bot_instance()` in `src/bot.py`
- Handlers access bot through this function — never pass bot as parameter
- All handler registration happens in `LearningBot._register_handlers()`
- New commands must be added in 3 places:
  1. Handler function in `src/handlers/`
  2. `_register_handlers()` in `src/bot.py`
  3. `_set_bot_commands()` menu list in `src/bot.py`

## Session Management

- Active quiz sessions stored in-memory: `bot.active_sessions[telegram_user_id]`
- Session is a plain `Dict[str, Any]` — not a model or dataclass
- Required session keys: `topic_id`, `topic_name`, `current_question`, `questions_answered`,
  `correct_answers`, `start_time`, `questions_per_batch`, `unseen_shown`, `unseen_target`,
  `shown_question_ids`, `answer_mapping`, `correct_displayed`
- Session created in `create_session()`, ended in `end_session()`
- Sessions are NOT persisted — lost on bot restart (by design)

## Callback Data Format

All inline button callbacks use colon-separated prefixes:

| Prefix             | Handler                    | Example              |
|---------------------|----------------------------|----------------------|
| `topic:`           | `topic_selection_callback` | `topic:3`            |
| `answer:`          | `answer_callback`          | `answer:B`           |
| `explain:`         | `show_explanation_callback`| `explain:42`         |
| `next`             | `next_question_handler`    | `next`               |
| `settings:batch:`  | `settings_batch_callback`  | `settings:batch:15`  |
| `stats:`           | `topic_stats_callback`     | `stats:2`            |
| `stats:back`       | `stats_back_callback`      | `stats:back`         |
| `reset_confirm:`   | `reset_confirm_callback`   | `reset_confirm:3`    |
| `reset_execute:`   | `reset_execute_callback`   | `reset_execute:3`    |

- New callbacks must follow `prefix:value` pattern
- Register order matters — more specific patterns before generic ones
  (e.g., `stats:back` before `stats:`)

## Answer Shuffling

- Choices are shuffled at display time via `_shuffle_choices()` in both
  `src/handlers/callbacks.py` and `src/handlers/quiz.py`
- `answer_mapping` maps displayed letter → original DB letter
- `correct_displayed` stores the shuffled position of the correct answer
- When showing "Correct answer" feedback, always use `session['correct_displayed']`,
  never `question.correct_answer` (that's the DB position, not what user saw)

## Handler File Organization

| File                        | Responsibility                              |
|-----------------------------|---------------------------------------------|
| `src/handlers/commands.py`  | `/start`, `/help`, `/topics`, `/stats`, `/cancel` |
| `src/handlers/quiz.py`      | `next_question_handler` (next question flow) |
| `src/handlers/callbacks.py` | All inline button callbacks                 |
| `src/handlers/settings.py`  | `/settings` command and batch size callbacks |

- Keep handlers thin — business logic belongs in `Repository` or services
- All handlers are async functions accepting `(Update, ContextTypes.DEFAULT_TYPE)`
- Use `parse_mode="Markdown"` for formatted responses
