# One branch per industry: how we work

```
finchat (this repository)
main                      code, common prompts, tests. No industry content.
 ├── industry/insurance   main + industries/insurance/
 └── industry/health      main + industries/health/

finchat-knowledge (another repository, no industry branches)
main                      insurance/, health/: table pages, joins, rules, summary metrics
```

| I want to change | Branch from | Pull request into |
|---|---|---|
| Code, a common prompt, a test | `main` | `main` |
| An optional feature, such as voice | `main` | `main`, switched off (see below) |
| Wording or access of insurance | `industry/insurance` | `industry/insurance` |
| Tables, rules, joins of insurance | `main` of `finchat-knowledge` | the same |

Never fix code on an industry branch, and never merge an industry branch into `main`. The pipeline stops both.

## Optional features: a switch, never a branch

Some clients want a feature and others do not. All of them get the same code; the settings of each deployment switch it on or off.
With a branch per feature, three features already give eight combinations, and every fix must be merged into each one.

To add a feature:

1. Put its code in one place of its own: one file (as `agents/deep_analysis.py`) or one folder.
2. Add a switch to `config.py`, named after the feature, **`False` by default**: `deep_analysis: bool = False`.
3. Ask for the switch in one or two places of the common code, not all over it.
4. A heavy library: an optional install in `pyproject.toml`, imported only when the switch is on.
5. Test both ways: on, the feature works; off, nothing changes.
6. Add it to `.env.example` and to `config/environments/base.example.yaml`.

A client that wants it sets it to `true` in the settings of its own deployment. A feature never goes on an industry branch, also when only one
industry uses it today. A short-lived working branch for a pull request into `main` is fine; it is deleted after the merge.

## What runs by itself

| When | File | What |
|---|---|---|
| Every pull request | `azure-pipelines.yml` | `check_branch.py`: an industry branch changes only its own folder, `main` gets no industry content. Then the tests |
| Every change of `main` | `azure-pipelines-sync.yml` | `sync_branches.py`: merges `main` into every industry branch, checks, tests, pushes |

The set-up steps (branch policies, permission to push) are at the top of both files. **Without the branch policy the check only warns.**

## When the automatic merge says "needs a person"

That branch was left as it was; the others were updated.

| Message | Do this |
|---|---|
| `merge conflict: <file>` | Someone changed that file on the industry branch. Take the version of `main`, and bring the change to `main` if it is still needed |
| `may only change industries/...` | The same, without a conflict: move the listed files to `main` |
| `tests failed` | The new code does not fit this industry's content. Fix the content on the branch, or the code on `main` |
| `push refused` | The branch moved meanwhile (run it again), or the build account may not push |

Try it on your own computer, nothing is pushed: `python ci/sync_branches.py`.

## A new industry

1. `git checkout -b industry/health origin/main` (lower-case letters, digits and `_`).
2. Create `industries/health/` with `pack.yaml`, `rbac.yaml` and `questions.example.yaml`, and `health/` in `finchat-knowledge`. Start from
   those of insurance and replace everything.
3. Check it, with `finchat_knowledge` next to `finchat_agents`: `INDUSTRY=health python -m finchat_agents.knowledge.loader`.
4. Push the branch. From now on it gets every change of `main`.

## Release

Build the package from the industry branch, under its own name, so two industries can never be mixed up:

```bash
sed -i 's/^name = "finchat"$/name = "finchat-insurance"/' pyproject.toml
pip wheel . --no-deps -w dist
```

The backend for insurance installs `finchat-insurance==1.0.0`; the one for health `finchat-health==1.0.0`. In the code both are
`finchat_agents`, so install only one, and set `INDUSTRY`. Do not commit the changed name.

## Good to know

- Everyone who can open the repository can see every branch. A client's content that others must not see needs its own repository.
- Real test questions (`industries/<name>/questions.yaml`) are ignored by git and never packaged.
