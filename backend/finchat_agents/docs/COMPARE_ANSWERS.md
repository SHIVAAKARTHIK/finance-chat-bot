# Comparing answers

This page is about comparing with Genie and with repeated runs. For scores, labels and the dashboard use
`python -m finchat_agents.eval.run` (`text2sql_kit/evaluation/README.md`); it reads the same questions file.

Checks two things: do the bot's answers match a reference (for example Genie), and does the same question give the same
answer every time. Nothing is compared with a stored number, because data changes with every load.

## 1. Write your questions

Create `finchat_agents/eval_cases/questions.yaml` (ignored by git). Use your own questions, not a hold-out set.

```yaml
cases:
  - id: q01
    question: How many account reconciliations are there, and how many are still open?
    reference_sql: |
      SELECT COUNT(*) AS reconciliations
      FROM lakehouse_mvpai.silver.adra_account_facts
    genie_answer: ""
```

| Field | Needed | What to put |
|---|---|---|
| `id` | Yes | A short unique name |
| `question` | Yes | The question as a user types it |
| `reference_sql` | Recommended | The SQL Genie shows under its answer, or a query you have checked. One SELECT with full table names |
| `genie_answer` | Optional | Genie's answer text, copied the same day |

## 2. Run it

From the `backend` folder:

```powershell
$env:RUN_LIVE="1"; .venv\Scripts\python -m finchat_agents.eval.compare finchat_agents\eval_cases\questions.yaml --repeat 3
```

It calls Bedrock and Databricks. Each question takes about as long as in the chat, times the number of repeats. Results are
saved after every question.

## 3. Read the results

In `finchat_agents/eval_reports/`: `compare_<time>.md` (one line per question) and `compare_<time>.csv` (one row per run
with the answer, SQL, tables, seconds, model calls, Databricks queries and `message_id`). Both contain data.

| Reference | Meaning |
|---|---|
| `match` | Every number of the reference result appears in the answer or its table |
| `partial` | Only some do |
| `differs` | None do |
| `reference_failed` | The reference query did not run or returned no numbers |
| `no_reference` | No reference SQL given |

`differs` does not say who is right: compare the bot's SQL with the reference SQL. A different table, filter, period or way
of counting is usually visible. For a slow or failed run, use its `message_id` with `LOG_QUERIES.md`.

Run it before and after a change with the same file to see whether the change helped.
