# Industry content

On `main` this folder holds only this file. Each industry lives on its own branch, `industry/<name>`, in `industries/<name>/`:
`pack.yaml`, `rbac.yaml`, `summary_metrics.yaml`, `knowledge_base/`, `questions.example.yaml`.

An industry branch may change nothing else. Code, common prompts and tests are changed on `main` and reach every industry branch by the
automatic merge. Rules and pipelines: `ci/README.md`.
