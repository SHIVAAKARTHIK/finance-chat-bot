# The knowledge base standard

A folder of Markdown and YAML that says what the data means. The kit reads it at start-up, checks it, and stops with a list of problems
when something is wrong. A working example: `examples/library/`.

```
rbac.yaml                 business areas, roles
knowledge_base/
  tables/<schema>.<table>.md     one page per table        required
  joins.yaml                     approved joins            required for questions over several tables
  rules.md                       rules for every query     required
  concepts/<area>.yaml           business terms            recommended
  domains/<area>.md              rules of one area         recommended
  glossary.md                    words users say           recommended
  source_rules.yaml              limits of single tables   optional (SQL_SOURCE_RULES)
  examples.yaml                  question and SQL          optional (SQL_EXAMPLES_ENABLED)
questions.yaml            questions with known answers     required before going live
```

## Table page

Front matter: `name`, `catalog` (always `__CATALOG__`), `schema`, `layer`, `domain`, `type` (fact, dim, view, table), `purpose`, `grain`
("one row per ..."), `primary_key`. When they apply: `entity_column`, `period_columns`, `pii_columns`, `no_sum_columns`,
`totals_need`, `built_from`, `synonyms`. Then a `## Columns` table with name, type, meaning, values and expression.

- **A table without a page cannot be queried.** The page is the permission.
- `domain` must be an area in `rbac.yaml`: it decides who may read the table.
- Columns in `pii_columns` are masked for roles without `pii_allowed`.

## Joins

Full key, cardinality, `status: approved`. Only approved joins are offered to the model. Before approving, check that the key is unique on
the "one" side: a wrong join gives wrong totals without any error.

## Concepts, rules, glossary

- A concept is something the business asks about: its table, what it means, its states (conditions) and measures (calculations).
- Write a rule once, in the most specific place: column, then table, then area, then `rules.md`.
- No figures, names or other data values in any of these files. They go out of date and mislead.

## Rules about single tables

`source_rules.yaml` holds rules that code enforces with `SQL_SOURCE_RULES=true`. Each has `table`, `kind` and `reason` (a sentence the agent
reads):

- `partial_coverage`: the table holds only some entities. A query must name them with `=` or `IN`; otherwise it is refused and pointed to
  `use_instead` (`mode: note`: it runs with a note). A list grouped by entity runs with a note. Needs `entity_column` on the table page.
- `default_filter`: `condition` holds the rows people normally mean. It is added to a simple query that does not use its columns; a query
  with joins or subqueries is refused, so the agent writes it in the right place.

## Questions with known answers

At least 10 to 20 real questions with reference SQL written by someone who knows the data. Run them after every change of the knowledge,
the kit or the model (how: `evaluation/README.md`).

## Who does what

| Step | Who |
|---|---|
| Draft table pages from a catalog export (`knowledge/generator.py`) | developer |
| Purpose, grain, concepts, rules | business expert, with the developer |
| Approve joins and reference answers | someone who knows the data |
