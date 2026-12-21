# From one repo to four

Decided on 22 December 2026: the industry content is on branches of the chatbot repo (`industry/<name>`), so there is no separate pack repo.
How the branches work: `ci/README.md`.

Do this last: after `kit_split.md` and `industry_pack.md`, and after the result has worked on Dev.

| Repo | Content | Pipeline makes |
|---|---|---|
| `text2sql-kit` | the content of `backend/text2sql_kit/` | package |
| `finchat`, branch `main` | the content of `backend/finchat_agents/` | nothing |
| `finchat`, branch `industry/insurance` | the same, plus `backend/finchat_pack_insurance/` as `industries/insurance/` (without `pyproject.toml`, `__init__.py`, `requirements.txt`) | package `finchat-insurance` |
| `finchat-backend` | company backend | image |
| `finchat-frontend` | company frontend | image |

"The content of" means: `pyproject.toml` is at the top of the new repo.

## Package repos

Each pipeline: run the tests, `python -m build` (or `pip wheel . --no-deps`), publish to the private feed (for example Azure Artifacts).
Raise the version in `pyproject.toml` and in the place it names. `ci/run_tests.py` runs the tests of `finchat`; it needs the kit installed.

**Never publish these packages to the public PyPI.**

## Backend repo

`requirements.txt` (exact versions, so a release never changes by itself):

```
text2sql-kit==0.1.0
finchat-insurance==0.1.0
```

Files in the backend's own folder, because they are not in any package:

| File | Where |
|---|---|
| Company guardrails, complete: `guardrail.yaml`, `packs/`, `overrides/`, `application_notes.md` | `guardrails/` |
| Settings per environment | `config/environments/base.yaml`, `dev.yaml` ... |
| Real users | `RBAC_FILE=<path>` when the pack's `rbac.yaml` does not hold them |
| Traces, saved Excel files | `traces/`, `outputs/` (must be writable; mount them to keep them) |

They are looked for in the folder the app is started from. Set `FINCHAT_HOME` when that is another one.

Adding the chat to the backend app: `mount_v3` as today (`docs/BACKEND_INTEGRATION.md`), not a plain `app.mount`: a mounted app does not
run its own start-up and shutdown.

Log in to the feed with a build secret, never with a token written in the Dockerfile or `requirements.txt`. Use `--index-url` with the private feed
only, not `--extra-index-url`: with both, someone could publish a package of the same name on the public index and it would be installed.

## Another industry

A new branch `industry/<name>`, and a second backend image that installs `finchat-<name>` with `INDUSTRY=<name>`. No new repo.
