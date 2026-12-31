# Creating the three repositories

You have this code in one folder (called `SOURCE` here) and three empty, private repositories: `finchat`, `text2sql-kit`, `finchat-knowledge`.
Copy the **content** of a folder, so `pyproject.toml` or `README.md` is at the top of the new repository.

## Which folder goes where

| From `SOURCE/backend/` | To | Leave out |
|---|---|---|
| `text2sql_kit/` | `text2sql-kit`, `main` | |
| `finchat_knowledge/` | `finchat-knowledge`, `main` | |
| `finchat_agents/` | `finchat`, `main` | `docs/laptop_changes/latency_phase1/`, `*.zip` |
| `finchat_pack_insurance/` | `finchat`, `industry/insurance`, folder `industries/insurance/` | `pyproject.toml`, `__init__.py`, `requirements.txt` |

Copy the hidden files too (`.gitignore`, `.env.example`). Never copy `.env`, real `config/environments/*.yaml` or `guardrails/packs/` into a repository.

## Steps

1. Clone the three repositories next to each other. Either keep the repository names as folder names and install them (see "One
   environment" below), or clone into the names of the Python packages, which also works without installing:

   ```powershell
   git clone <url of text2sql-kit> text2sql_kit
   git clone <url of finchat-knowledge> finchat_knowledge
   git clone <url of finchat> finchat_agents
   ```

2. Copy `text2sql_kit/`, `finchat_knowledge/` and `finchat_agents/` as in the table. Commit and push each on `main`.
3. In `finchat_agents`: `git checkout -b industry/insurance`, copy the pack to `industries/insurance/`, commit and push.
4. On that branch, run the tests from `finchat_agents`: `python ci/run_tests.py`. In `text2sql_kit`: `python -m pytest -q`.
5. Set up the pipelines. The steps are at the top of each `azure-pipelines*.yml`. Do the kit first, because `finchat` installs it from the feed.

## One environment, in the backend

All repositories sit in one ordinary folder. `node_modules` is in the frontend, `venv` in the backend. In the backend's
`requirements-dev.txt`, which only laptops use:

```
-e ../text2sql-kit
-e ../finchat-agent
```

Use the real folder names, keep the kit first, and run `pip install -r requirements-dev.txt` **from the backend folder** (pip reads `../`
from the current folder). The import names stay `text2sql_kit` and `finchat_agents`. `finchat-knowledge` is not installed: it holds
no code and is found next to `finchat-agent`; anywhere else, set `KNOWLEDGE_DIR`.

These lines only work where the folders exist, so never put them in `requirements.txt`: the server reads that one. It names fixed
versions from the company feed instead (`text2sql-kit==0.1.0`, `finchat==0.1.0`).

## One change for all industries

| Change in | Reaches every industry by |
|---|---|
| `finchat`, `main` | the automatic merge into each `industry/<name>` branch, tested on each one |
| `text2sql-kit` | a new version; raise it once on `main` of `finchat`, and the automatic merge does the rest |

So a new industry never copies code. It adds a branch with `industries/<name>/`, and a folder `<name>/` in `finchat-knowledge`.
