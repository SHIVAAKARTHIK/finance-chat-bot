---
name: vw_subsidiary_ledgers
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: Shows entity-level subsidiary ledger totals for assets; liabilities; equity; revenue and expenses.
grain: one row per legal entity and reporting period
primary_key:
- LEGAL_ENTITY
- NAME
entity_column: LEGAL_ENTITY
period_columns:
- DUE_DATE
pii_columns: []
synonyms: []
built_from:
- fact_trail_balance_extractions
- dim_ledger_fiscal_periods_v2
- dim_companies
known_issues: []
proposed_fields: []
reviewed: false
---

# vw_subsidiary_ledgers

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `LEGAL_ENTITY` | string |  |  | `LEGAL_ENTITY` |
| `ENTITY_NAME` | string |  |  | `ENTITY_NAME` |
| `DUE_DATE` | date |  |  | `DUE_DATE` |
| `NAME` | string |  |  | `NAME` |
| `STATUS` | string |  |  | `STATUS` |
| `TOTAL_ASSET` | double |  |  | `TOTAL_ASSET` |
| `TOTAL_LIABILITIES` | double |  |  | `TOTAL_LIABILITIES` |
| `TOTAL_EQUITY` | double |  |  | `TOTAL_EQUITY` |
| `TOTAL_REVENUE` | double |  |  | `TOTAL_REVENUE` |
| `TOTAL_EXPENSES` | double |  |  | `TOTAL_EXPENSES` |
