# Evaluation results for the dashboard (for the team member who builds it)

The chatbot scores its own answers and saves them in three tables. The dashboard only reads them, through the backend API.

| Table | One row per | Who may see it |
|---|---|---|
| `finance_chat_eval_runs` | evaluation run: percentages, speed, tokens | everyone with the dashboard |
| `finance_chat_eval_records` | question asked once: result, speed, tokens | everyone with the dashboard |
| `finance_chat_eval_details` | question, answer, SQL, what was wrong | only people who may see that data; checked by the backend |

They are in the app's own schema (`APP_CATALOG.APP_SCHEMA`, default `aiops`) and join on `run_id`, `case_id`, `repeat_no`. Same tables and
same dashboard code for every industry.

Labels on every run and record: `industry`, `client` (a code), `environment`, `engine`, `model`, `kit_version`, `pack_version` (with the
version of the knowledge base: `1.1.0+knowledge.1.0.0`). `engine` is the
SDK plus what was switched on, for example `own`, `own+deep`, `own+silver` (gold off). Please use the same labels in Azure
telemetry.

`result`: `correct`, `partial`, `could_not_answer`, `wrong`, `error`, `not_scored`. Watch `wrong` most: it must be zero.

## Set up, once per Databricks

```powershell
.venv\Scripts\python -m finchat_agents.eval.run --print-ddl
```

An admin runs the printed statements. They have not been tried on Databricks yet.

## Fill the tables

```powershell
$env:RUN_LIVE='1'; .venv\Scripts\python -m finchat_agents.eval.run --repeat 3 --save
```

`--save-details` also saves questions, answers and SQL.

## First queries

```sql
-- latest run per engine
SELECT * FROM <catalog>.aiops.finance_chat_eval_runs
QUALIFY ROW_NUMBER() OVER (PARTITION BY engine, model, environment ORDER BY executed_at DESC) = 1;

-- the newest wrong answers and errors
SELECT case_id, result, executed_at FROM <catalog>.aiops.finance_chat_eval_records
WHERE result IN ('wrong', 'error') ORDER BY executed_at DESC;
```

## The existing `gold.finance_chat_eval_results`

It is in a data layer, which the app must not write to, and has no engine, model, version or token columns. Check who writes to it before
moving the dashboard to the tables above.
