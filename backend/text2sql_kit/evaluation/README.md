# Evaluation

Ask questions with known answers, score them in code (no model judges a model), and keep the results in one format.

```python
from text2sql_kit.evaluation.runner import ask_text2sql, load_cases, run_cases, write_reports

run = await run_cases(ask_text2sql(bot), load_cases(path), labels=labels, deps=bot.deps, user=bot.everyone, repeat=3)
print(run.summary.correct_percent)
write_reports(run, folder)
```

## Cases

```yaml
cases:
  - id: q01
    question: How many books are overdue per branch?
    reference_sql: SELECT ...            # run at the same moment, so it never goes out of date
  - id: q02
    question: What is the salary of the director?
    expect: {kind: access_denied}        # must be refused; also: not_found, pii_restricted, numbers, text_contains
```

## Results

| `result` | Meaning |
|---|---|
| `correct` | every reference number is in the answer (within 0.5%), or the expectation is met |
| `partial` | some of them |
| `could_not_answer` | it said so, instead of giving a wrong figure |
| `wrong` | it gave an answer with other figures. The one that must be zero |
| `error` | it failed |
| `not_scored` | no reference, or the reference query did not run |

## The format dashboards read (`records.py`)

| Object | Holds | Who may see it |
|---|---|---|
| `EvalSummary` | one run: percentages, speed, tokens | everyone with the dashboard |
| `EvalRecord` | one question asked once: result, speed, tokens | everyone with the dashboard |
| `EvalDetail` | question, answer, SQL, what was wrong | **only people who may see that data** |

They join on `run_id`, `case_id` and `repeat`. Every summary and record carries the labels `industry`, `client` (a code), `environment`,
`engine`, `model`, `kit_version` and `pack_version`. Put the same labels on telemetry. `format` is raised when a column changes meaning.
