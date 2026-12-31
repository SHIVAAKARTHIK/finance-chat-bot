# Insurance pack

The wording and access of this industry. YAML only. What the chatbot knows about the tables is in `finchat_knowledge/insurance/`.

| File | What it holds |
|---|---|
| `pack.yaml` | assistant name, table layers, what to ask for when a question names none (company), wording used in the prompts, scope rules, fixed replies |
| `rbac.yaml` | business areas, and which role sees which |
| `question_bank/` | older test questions with expected answers, for `python -m finchat_agents.eval.scorecard` |
| `questions.yaml` | questions with known answers (git-ignored; start from `questions.example.yaml`) |

Not here: code, secrets (Key Vault), Databricks host and catalog (App Service settings), `guardrail.yaml` (company file).

## A new industry

1. Copy this folder to `finchat_pack_<name>` and change the name in `pyproject.toml` (3 places) and `pack.yaml`.
2. Rewrite `pack.yaml`. Replace `rbac.yaml`. Create `finchat_knowledge/<name>/` (see the README there).
3. Set `INDUSTRY=<name>` on that instance, and `APP_CATALOG` / `APP_SCHEMA` if its app tables are not in `aiops`. Create those
   tables once: `python -m finchat_agents.storage.aiops --create-tables` (`--print-ddl` only shows the SQL).
4. Have someone who knows the business review rules and joins.
