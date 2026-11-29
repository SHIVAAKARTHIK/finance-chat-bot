# Slow and unanswered hard questions

## Cause found
One time limit (`AGENT_MAX_SECONDS`, 300 s) covered both the analysis and the writing of the answer. When the analysis
used it up, the writer had no time and the user got "Partial answer: I stopped before finishing ...", even when queries
had already returned results. Reproduced with scripted fake models: one successful query, then a model call that hung.
Whether this is what happens to the slow questions on the laptop is not confirmed: it needs their logs
(`docs/LOG_QUERIES.md`, "Unfinished questions and trimmed requests").

## What changed
| Area | Now |
|---|---|
| Time for the answer | The analysis stops `ANSWER_RESERVE_SECONDS` (45 s) before the limit; the answer is written from what was found |
| Unfinished questions | Plain reply with the reason, findings of completed steps, up to 3 results, and an "incomplete" note |
| Nothing found | Fixed reply asking for a narrower question; no extra model call |
| Writer failure | The findings are shown instead of an internal "Partial answer" text |
| Retries (own loop) | A model call that timed out is tried at most twice (before: four times); other retries unchanged |
| Large conversations | Above `REQUEST_TRIM_TOKENS`: old lookup results removed, long old errors shortened |
| Oversized requests | Above `REQUEST_MAX_TOKENS` the request is not sent; the user is told |
| Large tool results | Cut at whole rows, with notes kept (before: cut mid-text, which could drop rows and warnings) |
| Logs | `unfinished` and `size_guard` rows in the events table |

Never trimmed: system prompt, question and context, the model's own text and SQL, query results, calculations, answers of
other agents, and results the model has not seen. The number check and answer tables read the full stored results.
Both engines (own loop and Anthropic SDK) follow the same size rules.

## Files changed (under `backend/finchat_agents/`)
- New: `runtime/size_guard.py`, `tests/test_slow_answers.py`, this report
- Runtime: `runtime/loop.py`, `runtime/sdk_loop.py`, `runtime/llm_call.py`, `runtime/retry.py`, `runtime/agent.py`,
  `runtime/tools.py`
- Models: `llm/types.py`, `llm/claude_bedrock.py`, `llm/gpt_oss_bedrock.py`
- Agents: `agents/orchestrator.py`, `agents/supervisor.py`, `agents/answer.py`
- Settings and docs: `config.py`, `.env.example`, `docs/LOG_QUERIES.md`

## Tests
Full suite with fakes: 526 passed, 30 skipped (live tests). Nothing was run on Bedrock or Databricks.

## Not covered
- This does not make a hard question faster in a normal run; trimming only helps conversations above 70,000 tokens.
- The Anthropic SDK engine keeps the SDK's own retries (a timed-out call can be tried three times, within the time limit).
- A single slow model call is still allowed `LLM_TIMEOUT_SECONDS` (120 s).

## Assumptions
- Sizes are estimated at 3 characters per token (on the high side); the limits are for the current Claude and gpt-oss
  models and can be changed in `.env`.
- An unfinished answer may show results of completed queries, clearly marked incomplete, rather than hiding them.
- The 300 s total is unchanged.

## Open questions
1. Is 300 s the right total for users, or should a question stop earlier?
2. Should unfinished answers show intermediate figures at all, or only say that the question could not be finished?
