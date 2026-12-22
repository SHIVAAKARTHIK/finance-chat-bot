# Finance Chat knowledge base

What the chatbot knows about the data: one folder per industry. Markdown and YAML only, no code and no prompts. This folder can become its
own repository as it is.

| In `<industry>/` | What it holds |
|---|---|
| `tables/` | one page per table: purpose, grain, keys, columns, known issues |
| `domains/`, `concepts/` | rules per business area; business terms and how they relate to tables |
| `rules.md` | how to query this data |
| `joins.yaml`, `joins_proposed.yaml` | approved joins; suggestions waiting for approval |
| `glossary.md`, `examples.yaml` | business terms; questions with SQL (off by default) |
| `client.yaml` | values that differ between clients, such as account ranges |
| `summary_metrics.yaml` | SQL of the scheduled summary cards |
| `INDEX.md`, `CONCEPTS.md` | generated, do not edit |
| `VERSION` | raise it with every release |

Not here: prompts, wording and access (`rbac.yaml`), which are in the chatbot repository. Never add passwords, or personal data of a client.

## Change something

1. Branch from `main`, edit, and rewrite the generated files: `INDUSTRY=insurance python -m finchat_agents.knowledge.loader --write-index`
   (with `finchat_agents` next to this folder, named `finchat_knowledge`).
2. Pull request into `main`. `azure-pipelines.yml` tests it with the chatbot.
3. To release: raise `VERSION`, merge, and tag the commit `<industry>-<version>`, for example `insurance-1.0.1`.
4. Put the new tag in the backend's pipeline. Nothing changes for users until then.

## A new industry

Create `<name>/` with at least `tables/`, `rules.md`, `glossary.md`, `joins.yaml` and `VERSION`. Its wording and access go on the
`industry/<name>` branch of the chatbot repository.
