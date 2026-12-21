# The reusable kit (company laptop)

Replaces the earlier `engines_split.md`. Agree it with the team first: it moves the engine files and most of `runtime/`, `tools/` and
`knowledge/`. The company versions are different and newer in places: **move the company's own files, never paste ours over them.**

| Goes to `backend/text2sql_kit/` | Stays in `finchat_agents/` |
|---|---|
| `runtime/`, `llm/`, `tracing/`, `access/`, `knowledge/` | `agents/`, prompts, `api/`, `integration/` |
| `tools/` except `actions.py` | `tools/actions.py` |
| engines, one file each in `engines/` | `guardrails/`, `memory/`, `storage/`, `summary/`, `eval/` (its scoring and reference queries go to the kit) |
| number check, text patterns, Databricks connection pool | `config.py` (chatbot settings), `pack.py` |

New files that can be copied whole: `app.py`, `README.md`, `KNOWLEDGE_STANDARD.md`, `pyproject.toml`, `testing.py`, `prompts/`, `examples/`,
`tests/test_library_example.py`, `evaluation/`, `tests/test_evaluation.py`.

## Order (a new branch; run all tests after each step)

1. **Engines contract.** Copilot: "In runtime, create engine.py from the shared parts of loop.py (result types, execute_tool, trimming,
   partial answer), then make agent.py find the engine by REACT_ENGINE. Change no behaviour. Show the diff." Attach our `runtime/engine.py`.
2. **Move the folders** in the left column to `backend/text2sql_kit/`. Copilot: "Fix every import after this move. In finchat_agents use
   `from text2sql_kit...`. Change nothing else."
3. **Settings.** Copilot, with our two `config.py` files and `finchat_agents/__init__.py` attached: "Split config.py: settings for models,
   engines, Databricks and limits go to KitSettings in text2sql_kit/config.py, the rest stay in a subclass. Keep every setting and
   default that is in our version. Register them with use_settings in finchat_agents/__init__.py."
4. **Cut the ties.** Copilot: "text2sql_kit must not import finchat_agents and must not contain finance, client or industry wording. List
   what is left, then fix it as in the attached files (audit.py, content.py, number_check.py, tools/databricks_sql.py)."
5. **Prove it:** run `tests/test_library_example.py` and `test_the_kit_knows_nothing_of_the_chatbot` (in `test_engines.py`).
6. Then `industry_pack.md`.

## Deployment

`text2sql_kit/` must be deployed next to `finchat_agents/` (see `deploy/Dockerfile.v3`), or installed. Without it the app does not start.
