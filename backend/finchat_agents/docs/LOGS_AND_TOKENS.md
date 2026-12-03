# Logs and tokens of one question

How to check one question in detail: every step in order, every model call, and what its tokens contain
(safety check, conversation memory and so on). For speed, Databricks calls and error queries, see `LOG_QUERIES.md`.

Run the SQL in the Databricks SQL Editor. All queries only read. In queries with `:message_id` or `:conversation_id`,
the editor shows a box for the value. The logs hold users' questions, SQL and some result values: share output only
with people allowed to see that data.

## 1. Where the logs are

| Place | One row per | What it has |
|---|---|---|
| `lakehouse_mvpai.aiops.finance_chat_messages` | Question | Total model calls, all token totals, route result, time |
| `lakehouse_mvpai.aiops.finance_chat_message_events` | Step (model call, tool call or check) | Step order, agent, model, input, cache read and output tokens |
| `lakehouse_mvpai.aiops.finance_chat_conversations` | Conversation | Memory summary and how far it goes |
| `finchat_agents/traces/events.jsonl` on the app server | Event | Cache **write** tokens per call, the route, the final answer event |

Rows are written in the background after the answer: wait a few seconds.

## 2. Token columns

### In `finance_chat_messages` (one question)

| Column | Meaning |
|---|---|
| `input_tokens` | Prompt tokens outside the cache |
| `cached_input_tokens` | Prompt tokens saved to the cache (write) **plus** reused from it (read) |
| `output_tokens` | Everything the models generated, reasoning included |
| `reasoning_tokens` | Part of `output_tokens`. Do not add it again |
| `llm_call_count` | Model calls that finished successfully |

**Total = `input_tokens` + `cached_input_tokens` + `output_tokens`**

### How the screen shows the same numbers

| Screen | Calculation |
|---|---|
| Input | `input_tokens` + `cached_input_tokens` |
| Output | `output_tokens` - `reasoning_tokens` |
| Reasoning | `reasoning_tokens` |
| Total | Same total as above |

### In `finance_chat_message_events` (one step)

`input_tokens`, `cache_read_tokens` and `output_tokens`, filled only for model calls. This table has **no cache write
and no reasoning column**. So per question:

**Cache write = `cached_input_tokens` - sum of `cache_read_tokens`**

### About cached and reasoning tokens

- Claude prompts go almost fully through the cache, so `input_tokens` of a Claude call can be just a few tokens.
  The question text is then inside the cached tokens. "Cached" does not mean "old".
- gpt-oss calls normally show their whole prompt as `input_tokens`.
- With `claude-sonnet-5`, the app turns thinking off, so reasoning tokens come from gpt-oss calls only. With the default
  `converse` connection it is an estimate (about 4 characters a token).
- The app does not read a thinking count from Claude. With a Claude model that thinks, `reasoning_tokens` can be too low.

### Slow or silent model calls

| In the events | Meaning |
|---|---|
| `llm_retry` row (status error) | The call failed or timed out and was tried again; the row says why |
| Model call with status error, then a model call by Claude for the same agent | gpt-oss did not reply in time and Claude replied instead (`ANSWER_TIMEOUT_SECONDS`) |

With `ANSWER_MODEL=claude` (default) the answer writer and general answers show the Claude model, and their prompt is
mostly in the cached tokens. gpt-oss then appears only for summaries and titles.

## 3. What is inside a question's tokens

| Part | Model call that carries it | `step_name` in the logs | In the question's tokens? |
|---|---|---|---|
| Safety check of the question (guardrails) | One Claude call at the start | `guardrails` | **Yes** |
| Company rules text (guardrail folder) | Added to the instructions of the safety check, supervisor, knowledge agent, action agent and answer writer | Inside those agents | **Yes**, not shown separately |
| Rule checks done in code (hiding sensitive text, access, data rules, number check, output filter) | None | `input_redaction`, `access_check`, `data_check`, `number_check`, `output_check` | No tokens |
| Scope decision | Taken from the supervisor's first call | `scope_check` | Counted in `supervisor` |
| AWS Bedrock content filter (only if configured) | An AWS service, not a model call of this app | `content_filter_input`, `content_filter_output` | No |
| Conversation memory sent to the model (summary, earlier questions, recent turns) | Supervisor; also the long route after a failed fast route | `supervisor` | **Yes**, not shown separately |
| User hint (for example "all companies") | Supervisor and fast route | `supervisor`, `fast_path` | **Yes** |
| Writing the conversation summary (memory) | One gpt-oss call **after** the answer, only when the turns not yet summarised pass the threshold | No row | **No** |
| User memory (habits) | Calculated in code | No row | No model call |
| Loading the conversation | Database read | `load_context` | No tokens |
| Planning and routing | Supervisor | `supervisor` | **Yes** |
| Fast route SQL writing | One or two Claude calls | `fast_path` | **Yes** |
| Finding tables | Claude | `catalog_agent` | **Yes** |
| Writing and running SQL | Claude | `sql_agent` | **Yes** |
| Deeper analysis, actions | Claude | `analyst_agent`, `action_agent` | **Yes** |
| General knowledge answers | gpt-oss | `knowledge_agent` | **Yes** |
| Final wording | gpt-oss | `answer_writer` | **Yes** |
| Second wording when a number is not found in the data | One more answer writer call | `answer_writer`, `number_check_rewrite` | **Yes** |
| Failed or retried model calls | | A `failed` row with no tokens, or no row for a retry | **No** (the provider may still bill them) |
| Safety check blocks the question while the supervisor call is still running | Supervisor call is cancelled | No row | **No** (may still be billed) |
| Health checks and warm-up | Small test calls | No row | **No** |
| Scheduled summary cards | Separate job | `finance_chat_summary_runs` table | Counted there, not in chat questions |

The `guardrails` step name is the model call. The guardrail **decision** rows use the check name (`input_check` and so on).

## 4. Step order

- `step_order` numbers **every** step of a question, starting at 1: model calls, tool calls and checks.
- A step gets its number when it is recorded, normally when it **finishes**. A step that calls another agent
  (`ask_sql_agent`) therefore comes **after** that agent's own steps.
- Steps that run at the same time can be mixed.
- If you filter on `model_name IS NOT NULL`, numbers look skipped: the tool and check rows are hidden.
- Routing and agent start events are not in the table. They are in the local file.

A question usually starts like this: `load_context`, `input_redaction`, `access_check`, then the safety check and the
supervisor's first call.

## 5. Check one question, step by step

### Query 1: find the question and its totals

```sql
SELECT message_id, conversation_id, turn_index, created_at, question_text, status, llm_call_count,
       input_tokens, cached_input_tokens, output_tokens, reasoning_tokens,
       input_tokens + COALESCE(cached_input_tokens, 0) + output_tokens AS total_tokens,
       total_latency_ms / 1000 AS seconds
FROM lakehouse_mvpai.aiops.finance_chat_messages
ORDER BY created_at DESC
LIMIT 20;
```

Copy the `message_id`.

### Query 2: every step in order

```sql
SELECT step_order,
       get_json_object(input_payload, '$.agent')  AS agent,
       step_name,
       CASE WHEN model_name IS NULL THEN 'tool or check' ELSE 'model call' END AS kind,
       model_name,
       status,
       duration_ms,
       input_tokens,
       cache_read_tokens,
       output_tokens,
       get_json_object(output_payload, '$.tool_calls') AS model_asked_for,
       get_json_object(output_payload, '$.decision')   AS decision
FROM lakehouse_mvpai.aiops.finance_chat_message_events
WHERE message_id = :message_id
ORDER BY step_order;
```

To see what a step received or returned, add `input_payload` and `output_payload` (long texts are shortened).
The full prompt sent to a model is not saved.

### Query 3: tokens and calls by part

```sql
SELECT CASE step_name
         WHEN 'guardrails'      THEN '1 safety check'
         WHEN 'supervisor'      THEN '2 supervisor (routing and memory)'
         WHEN 'fast_path'       THEN '3 fast route SQL'
         WHEN 'catalog_agent'   THEN '4 finding tables'
         WHEN 'sql_agent'       THEN '5 SQL agent'
         WHEN 'analyst_agent'   THEN '6 analyst'
         WHEN 'action_agent'    THEN '7 actions'
         WHEN 'knowledge_agent' THEN '8 general knowledge'
         WHEN 'answer_writer'   THEN '9 final wording'
         ELSE step_name
       END                      AS part,
       model_name,
       COUNT(*)                 AS calls,
       SUM(input_tokens)        AS input_tokens,
       SUM(cache_read_tokens)   AS cache_read_tokens,
       SUM(output_tokens)       AS output_tokens,
       SUM(duration_ms) / 1000  AS seconds
FROM lakehouse_mvpai.aiops.finance_chat_message_events
WHERE message_id = :message_id AND model_name IS NOT NULL
GROUP BY step_name, model_name
ORDER BY part;
```

### Query 4: do the steps add up to the totals?

```sql
WITH calls AS (
  SELECT message_id,
         COUNT_IF(status = 'ok')      AS ok_calls,
         COUNT_IF(status = 'failed')  AS failed_calls,
         SUM(input_tokens)            AS step_input,
         SUM(cache_read_tokens)       AS step_cache_read,
         SUM(output_tokens)           AS step_output
  FROM lakehouse_mvpai.aiops.finance_chat_message_events
  WHERE message_id = :message_id AND model_name IS NOT NULL
  GROUP BY message_id
)
SELECT m.llm_call_count, c.ok_calls, c.failed_calls,
       m.input_tokens,  c.step_input,
       m.output_tokens, c.step_output,
       m.cached_input_tokens, c.step_cache_read,
       m.cached_input_tokens - c.step_cache_read AS cache_write_tokens
FROM lakehouse_mvpai.aiops.finance_chat_messages m
JOIN calls c ON c.message_id = m.message_id;
```

| Compare | Should be |
|---|---|
| `llm_call_count` and `ok_calls` | Equal |
| `input_tokens` and `step_input` | Equal |
| `output_tokens` and `step_output` | Equal |
| `cache_write_tokens` | Zero or more |

A difference usually means that a log row was not written (see `write_failures` in `/v3/health`) or that the question
is still `processing`.

### Query 5: guardrail decisions of the question

```sql
SELECT step_order, step_name AS check_name,
       get_json_object(output_payload, '$.decision') AS decision,
       get_json_object(output_payload, '$.rule')     AS rule,
       get_json_object(output_payload, '$.reason')   AS reason
FROM lakehouse_mvpai.aiops.finance_chat_message_events
WHERE message_id = :message_id AND get_json_object(output_payload, '$.decision') IS NOT NULL
ORDER BY step_order;
```

### Query 6: which route did recent questions take?

```sql
SELECT m.created_at, m.question_text, m.llm_call_count,
       m.input_tokens + COALESCE(m.cached_input_tokens, 0) + m.output_tokens AS total_tokens,
       CASE
         WHEN COUNT_IF(e.step_name = 'fast_path') > 0
          AND COUNT_IF(e.step_name IN ('catalog_agent', 'sql_agent', 'analyst_agent')) > 0 THEN 'fast, then long'
         WHEN COUNT_IF(e.step_name = 'fast_path') > 0 THEN 'fast'
         WHEN COUNT_IF(e.step_name IN ('catalog_agent', 'sql_agent', 'analyst_agent')) > 0 THEN 'long'
         WHEN COUNT_IF(e.step_name = 'knowledge_agent') > 0 THEN 'general knowledge'
         ELSE 'other'
       END AS route,
       concat_ws(', ', collect_set(e.step_name)) AS agents
FROM lakehouse_mvpai.aiops.finance_chat_messages m
JOIN lakehouse_mvpai.aiops.finance_chat_message_events e ON e.message_id = m.message_id
WHERE e.model_name IS NOT NULL
GROUP BY m.message_id, m.created_at, m.question_text, m.llm_call_count, m.input_tokens,
         m.cached_input_tokens, m.output_tokens
ORDER BY m.created_at DESC
LIMIT 20;
```

### Query 7: which parts used the most tokens in the last 7 days?

```sql
SELECT step_name AS agent, model_name, COUNT(*) AS calls, COUNT(DISTINCT message_id) AS questions,
       SUM(input_tokens) AS input_tokens, SUM(cache_read_tokens) AS cache_read_tokens,
       SUM(output_tokens) AS output_tokens
FROM lakehouse_mvpai.aiops.finance_chat_message_events
WHERE model_name IS NOT NULL AND created_at >= current_timestamp() - INTERVAL 7 DAYS
GROUP BY step_name, model_name
ORDER BY cache_read_tokens DESC;
```

Cache write is not in this table, so compare questions with query 1 for full totals.

## 6. Conversation memory

Memory tokens are not recorded separately. They are part of the supervisor's prompt. These show what the memory holds.

```sql
SELECT conversation_id, turn_count, summary_through_turn, context_start_turn,
       length(summary)                      AS summary_characters,
       CAST(length(summary) / 4 AS INT)     AS summary_tokens_estimate,
       summary
FROM lakehouse_mvpai.aiops.finance_chat_conversations
WHERE conversation_id = :conversation_id;
```

How the supervisor's tokens change over a conversation:

```sql
SELECT m.turn_index, m.question_text, m.standalone_question,
       COUNT(e.event_id)          AS supervisor_calls,
       SUM(e.cache_read_tokens)   AS supervisor_cache_read,
       SUM(e.output_tokens)       AS supervisor_output
FROM lakehouse_mvpai.aiops.finance_chat_messages m
LEFT JOIN lakehouse_mvpai.aiops.finance_chat_message_events e
       ON e.message_id = m.message_id AND e.step_name = 'supervisor' AND e.model_name IS NOT NULL
WHERE m.conversation_id = :conversation_id
GROUP BY m.message_id, m.turn_index, m.question_text, m.standalone_question
ORDER BY m.turn_index;
```

New history text is first **written** to the cache, which this table does not show. For the full prompt size of a
call, use the local file below.

Settings (environment variables): `HISTORY_TOKEN_BUDGET` limits the recent turns sent word for word, and
`SUMMARY_TOKEN_THRESHOLD` decides when the summary is rewritten (both default 3000).

## 7. Local trace file (PowerShell, from the `backend` folder)

It has what the tables do not: cache write per call, the route and the final answer event.
It does not have the `load_context` step.

Load the latest events and pick the last question:

```powershell
$e = Get-Content finchat_agents\traces\events.jsonl -Tail 2000 -Encoding utf8 | ConvertFrom-Json
```

```powershell
$id = ($e | Where-Object type -eq "answer" | Select-Object -Last 1).message_id
```

```powershell
$q = $e | Where-Object message_id -eq $id
```

Each model call with all token types and the full prompt size:

```powershell
$q | Where-Object type -eq "llm_call" | Select-Object agent, step, input_tokens, cache_write_tokens, cache_read_tokens, output_tokens, @{n="prompt_total";e={$_.input_tokens + $_.cache_write_tokens + $_.cache_read_tokens}}, duration_ms | Format-Table -AutoSize
```

Totals:

```powershell
$q | Where-Object type -eq "llm_call" | Measure-Object input_tokens, cache_write_tokens, cache_read_tokens, output_tokens -Sum | Select-Object Property, Sum
```

Route and final result:

```powershell
$q | Where-Object { $_.type -eq "route" -or $_.type -eq "answer" } | ForEach-Object { $_.type; $_.payload | ConvertTo-Json }
```

## 8. Checklist for one question

| # | Check | Where |
|---|---|---|
| 1 | Total tokens match the screen | Query 1 |
| 2 | All steps, in order, none failed | Query 2 |
| 3 | Which part used the most | Query 3 |
| 4 | Steps add up to the totals | Query 4 |
| 5 | Safety checks allowed, blocked or changed something | Query 5 |
| 6 | Fast or long route | Query 6 |
| 7 | Memory used in a follow-up | Section 6 |
| 8 | Cache write per call, route reason | Section 7 |

## Example (made-up numbers)

| Part | Calls | Input | Cache write | Cache read | Output |
|---|---|---|---|---|---|
| Safety check | 1 | 2 | 0 | 3,000 | 100 |
| Supervisor | 1 | 2 | 500 | 6,000 | 200 |
| Fast route SQL | 1 | 2 | 8,000 | 0 | 400 |
| Final wording (gpt-oss) | 1 | 2,000 | 0 | 0 | 300 |
| **Total** | **4** | **2,006** | **8,500** | **9,000** | **1,000** |

Here `cached_input_tokens` is 17,500 and the total is 2,006 + 17,500 + 1,000 = 20,506.
