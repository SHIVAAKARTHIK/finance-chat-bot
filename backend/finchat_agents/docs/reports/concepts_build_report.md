# Concepts build: shared mechanisms, concepts layer and business areas (2026-11-29)

Source: the approved business domain references. Only definitions, formulas, joins and traps were taken; no figures from
the data. Nothing was run on Databricks or Bedrock. Nothing is committed or pushed.

## What changed

### For every business area

| Change | Effect |
|---|---|
| Rules per business area in `knowledge/domains/<area>.md` | The SQL step and the table search receive only the rules of the areas a question is about, limited to the user's role |
| Definitions match the way people ask | Plurals and split words match ("reconciliations are open"); a longer term wins over a shorter one; other areas' terms are left out |
| Tables named by a specific term come first | "How many reconciliations are open" now starts with the reconciliation table, not payables |
| Claude temperature is sent | 0 for routing and SQL, so the same question should give the same query more often. Setting `CLAUDE_SEND_TEMPERATURE` (default true) |
| Joins that only drop rows are refused | Declared on the table page (`orphans` on a lookup table). A join used to filter or label is allowed, with a note |
| Columns that must not be summed are refused | Declared on the table page (`no_sum_columns`) |
| Unreliable tables are refused with the reason | Page issue `unreliable` plus `superseded_by` |
| Comparison runner | `eval/compare.py`, see `../COMPARE_ANSWERS.md`: your questions, several runs, reference query run live |

### Reconciliations

Rules file (open, finalized, outstanding, company records, latest period, balances, people, transactions), glossary term
"outstanding", join from transactions to account rows, three example queries that compute the latest period from the data
and do not drop rows without a company record, and company-record notes without fixed keys.

### Fixed assets

Rules file (current assets, register as the source, book value, accumulated depreciation, duplicates, workbench traps,
disposals), column meanings and notes for the 8 gold views, glossary terms, join from asset books to transactions
including the company, four example queries. `fa_disposal_trends` is no longer used. `MONTHLY_DEPRECIATION` and the
capitalization amount cannot be summed.

## Concepts layer (added the same day)

Our own layer; no Genie feature is used (decided 2026-11-29).

| Part | Where |
|---|---|
| Concepts: table, meaning, words, states (SQL conditions), measures (SQL calculations), fields, relations | `knowledge/concepts/<area>.yaml` |
| Checks at load: tables, columns, conditions, calculations and joins must agree with the table pages; a term is defined once | `knowledge/concept_map.py`, `knowledge/loader.py` |
| Concepts of a question are given to the table search step, the SQL step and the fast path, within the user's role | `agents/specialists.py`, `agents/fast_path.py` |
| Readable map with relationship diagrams (generated) | `knowledge/CONCEPTS.md` |

37 concepts: general ledger and statements 8, fixed assets 7, reconciliations 5, payables and
procurement 5, receivables 5, cash 5, subledger 2; 26 states, 48 measures, 56 fields,
18 relationships. Terms of these areas moved from `glossary.md` into the concepts files; the glossary lookup still finds them.

**Audit and controls is not added.** Its tables have no business area, so the bot cannot query them. Adding them changes
who can see employee access data and needs a decision.

To add an area: create `knowledge/concepts/<area>.yaml`, remove its terms from `glossary.md`, run
`python -m finchat_agents.knowledge.loader --write-index`, run the tests.

Design choices: a concept guides the agents and routes nothing; measure definitions are part of concepts as hints, which
needs agreement against the "no KPI registry" rule; companies and periods are read from the data, never listed.

## Remaining areas (added after the first two)

- Rules and concepts for payables with procurement, receivables, cash, subledger and general ledger with statements.
- New check: a page can require columns that a total must filter or group by (`totals_need`), used for the balance sheet
  and the summary tables, so retained earnings are not counted twice and different figures are not added together.
- Summary tables that pick figures by name are described without measures: the project rules out KPI features, and a test
  enforces it.
- Bank identifiers (IBAN, SWIFT, sort code) are now treated as personal data.
- Three approved joins (purchase order lines, invoice journal lines, open receivables to customers) and six example
  queries.

Left out because the business has not settled them: how balance sheet dates combine, the meaning of the MATCHED invoice
status, which cash view version applies, and which source is the default when the same figure differs between views
(income statement is used for revenue and net income, as the statements reference says).

## Tests

`pytest finchat_agents/tests`: 507 passed, 30 skipped (live tests). New: `test_domain_knowledge.py`, `test_compare.py`,
`test_concepts.py`.
Updated: three tests that expected no temperature, and three knowledge tests (join count, replaced tables).
All example queries pass the new checks. The guardrail check was not run here (no guardrail configuration on this machine).

## Not verified

- Whether answers improve: needs a comparison run on the laptop.
- Claude on Bedrock accepting the temperature in the request body (tested with a mock network only).
- The new example queries (marked `verified: false`).

## Assumptions

1. `knowledge/domains/` is part of the knowledge layer; SPEC section 5 does not list it.
2. "How many reconciliations": the bot gives the total and the not-finalized count (SPEC: answer, then offer the other).
   The business reference says to ask first; changing that needs your decision.
3. "Outstanding" means not Approved, including finalized accounts with another status; the answer says so.
4. Fixed asset counts and cost come from the gold register; the duplicate check stays until the data shows none.
5. Disposal counts come from the disposal workbench, as the reference says.
6. Joins keep the company in the key even where the reference joins on the asset number only.

## Not done

- Audit and controls (needs a decision on access).
- Request size guard, clearer reply when time runs out, retry limits.
- The old scorecard and older examples still hold stored numbers; use the comparison runner instead.
- The asset journal join needs an expression, which `joins.yaml` cannot express: it is described in the rules file.

## Open questions

- Catalog export refresh: stored values on table pages are from an older load.
- Query results listed with the domain documents (duplicates, reconciliation rows, balance sheet method and others).
- Default source and year for revenue and net income, before the general ledger rules are written.
- These knowledge files come from internal business documents: confirm before they are pushed to the public repository.
