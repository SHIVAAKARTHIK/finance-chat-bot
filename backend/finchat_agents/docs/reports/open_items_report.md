# Four open items

## What changed
| Item | Now |
|---|---|
| Counts of people | `COUNT(col)`, `COUNT(DISTINCT col)` and `approx_count_distinct(col)` written directly on a personal-data column are shown. Anything built from the column stays masked; filtering or grouping by it is still refused |
| `/v3` clear context | A failure returns "The context could not be cleared right now."; the reason goes to the application log |
| Daily question limit | `DAILY_QUESTION_LIMIT` (0 = off): questions per user in any 24 hours. A refused question reaches no model and is not stored |
| SDK engine retries | Same rules as our loop: a timed-out call at most twice, busy or server errors up to four times; no tool runs twice |

## Files changed (under `backend/finchat_agents/`)
- New: `api/daily_limit.py`, `tests/test_open_items.py`, this report
- Changed: `tools/sql_guard.py`, `api/router.py`, `api/service.py`, `config.py`, `.env.example`, `runtime/retry.py`,
  `runtime/sdk_loop.py`, `docs/GUARDRAILS.md`, `docs/reports/slow_answers_report.md`

## Tests
Full suite with fakes: 551 passed, 30 skipped (live tests). Nothing was run on Bedrock or Databricks; the history query of
the daily limit has not been run on Databricks.

## Assumptions
- A plain count of a personal-data column is not personal data. A count through a sub-query column stays masked, to keep
  the rule simple.
- The limit is "any 24 hours", not a calendar day, so it does not depend on a time zone. It applies to every role.
- If the chat history cannot be read, the limit counts only what this app server has seen, so users are not blocked by a
  storage problem.

## Open questions
1. Which daily limit, if any, should be set?
2. Should some roles have a different limit?
