---
name: mc_actual_cash_balance_by_bank_ac
schema: gold
layer: gold
domain: cash
type: view
status: active
purpose: Shows actual cash balance for each bank account and legal entity.
grain: one row per bank account and legal entity
primary_key:
- LEGAL_ENTITY
- BANK_ACCOUNT_ID
entity_column: LEGAL_ENTITY
period_columns: []
pii_columns: []
synonyms: []
built_from:
- dim_bank_account_table_bi_entities
- fact_ledger_journal_lines
known_issues: []
proposed_fields: []
reviewed: false
---

# mc_actual_cash_balance_by_bank_ac

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `BANK` | string |  |  | `BANK` |
| `LEGAL_ENTITY` | string |  |  | `LEGAL_ENTITY` |
| `CURRENCY` | string |  |  | `CURRENCY` |
| `BALANCE` | string |  |  | `BALANCE` |
| `BANK_ACCOUNT_ID` | string |  |  | `BANK_ACCOUNT_ID` |
