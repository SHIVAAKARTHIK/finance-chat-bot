# finchat: the chatbot

The same code for every industry. What belongs to one industry (wording, access, table knowledge) is never in here on `main`.

| Folder | What |
|---|---|
| `agents/`, `agents/prompts/` | the agents and their prompts; industry words are filled in from `pack.yaml` |
| `api/`, `integration/` | the `/v3` routes and the connection to a backend |
| `guardrails/`, `memory/`, `summary/`, `storage/` | safety rules, conversation memory, daily summary job, app tables |
| `config.py`, `config/environments/` | settings; every optional feature is a switch, off by default |
| `eval/`, `tests/` | quality measurements and tests |
| `ci/` | pipelines, and how the industry branches work |

It needs two other repositories: `text2sql-kit` (installed as a package) and `finchat-knowledge` (`KNOWLEDGE_DIR`).
The folder on disk must be named `finchat_agents`: `git clone <url> finchat_agents`.

**One change for all industries:** change `main`. The pipeline merges it into every `industry/<name>` branch, tests it there, and says which one
needs a person. Start with `ci/README.md`. Rules of the project: `docs/SPEC.md`.
