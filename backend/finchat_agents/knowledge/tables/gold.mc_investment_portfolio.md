---
name: mc_investment_portfolio
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: Shows investment portfolio holdings and their recorded value.
grain: one row per company and main account
primary_key:
- COMPANY
- MAIN_ACCOUNT_ID
entity_column: COMPANY
period_columns: []
pii_columns: []
synonyms: []
built_from:
- fact_kpmg_general_journal_account_entries
- dim_main_accounts
known_issues:
- code: duplicates
  note: 81 exact duplicate rows in the latest export (88.0%). Check duplicates at the grain before counting or summing; warn
    the user.
proposed_fields: []
reviewed: false
---

# mc_investment_portfolio

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `HOLDING` | string |  |  | `HOLDING` |
| `COMPANY` | string |  |  | `COMPANY` |
| `MAIN_ACCOUNT_CATEGORY` | string |  |  | `MAIN_ACCOUNT_CATEGORY` |
| `VALUE` | decimal |  |  | `VALUE` |
| `MAIN_ACCOUNT_ID` | string |  |  | `MAIN_ACCOUNT_ID` |
