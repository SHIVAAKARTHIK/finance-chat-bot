# text2sql-kit

Ask a database questions in plain words. The kit brings the agent engines, the data tools with their safety checks, and a standard
for the knowledge base. A project brings its knowledge, its connection and its wording.

```python
from text2sql_kit.app import Text2SQL

bot = Text2SQL(about="the public library")
answer = await bot.ask("How many books are overdue?")
print(answer.answer, answer.sql)
```

## Start a project

1. Install: `pip install ./text2sql_kit`.
2. Write the knowledge base: [KNOWLEDGE_STANDARD.md](KNOWLEDGE_STANDARD.md). Copy `examples/library/` to start.
3. Set the environment: `KNOWLEDGE_DIR`, `DATABRICKS_CATALOG`, the Databricks connection and the model (names: `config.py`).
4. Check it: `python -m text2sql_kit.knowledge.loader --root <folder>`.
5. Choose the SDK with `REACT_ENGINE`:

| Value | Who runs the loop | Models |
|---|---|---|
| `own` (default) | our Python loop | Claude and others |
| `anthropic_sdk` | Anthropic SDK tool runner | Claude |

The tools are the same for both. A new SDK is one more file like those in `engines/` (rules: `runtime/engine.py`).

## What is inside

| Folder | What |
|---|---|
| `app.py` | `Text2SQL`: one agent, one call |
| `engines/` | one file per SDK |
| `runtime/` | agent, tool running, budgets, retries |
| `tools/` | `run_sql`, `search_tables`, `describe_table`, `get_join_path`, `calculate` ..., SQL guard (with `SQL_CHECK_COLUMNS`, `SQL_ROUTED_TABLES`, `SQL_PROBLEM_CAP`, `SQL_CHECK_VALUES`, off by default), `build_values` (the job for the file of stored values), connections |
| `knowledge/` | reads, checks and searches the knowledge base; drafts table pages from a catalog export |
| `access/`, `content.py`, `number_check.py` | roles, cleaning of results, numbers must come from the data |
| `evaluation/` | asks questions with known answers and scores them: [evaluation/README.md](evaluation/README.md) |
| `llm/`, `tracing/` | model providers, trace events |

Always on: one read-only SELECT, only tables with a page, only the user's business areas, personal data masked, limits on queries,
steps and time. Numbers that are in no result go back to the model, at most twice; what is left is in `answer.unsupported_numbers`.

## Bigger projects

`Text2SQL` is one agent. For routing, several agents, memory or an API, use the parts directly: `Knowledge.load`, `build_data_tools`,
`Agent`, and `use_settings` with your own subclass of `KitSettings`. Call `use_settings` before importing the rest of the kit.

## Limits

- The SQL checks understand the Databricks dialect only. Another database needs a client that translates (see the library example).
- One project per process: settings are read when the kit is imported.
