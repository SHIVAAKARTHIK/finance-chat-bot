---
name: manage_close_adra_unreconciled_accounts
schema: gold
layer: gold
domain: recon
type: view
status: active
purpose: Lists unreconciled ADRA accounts with GL/supporting balances and their difference.
grain: one row per account; entity and period
primary_key:
- ACCOUNT
- LEGAL_ENTITY
- PERIOD_NAME
entity_column: LEGAL_ENTITY
period_columns:
- PERIOD_NAME
pii_columns: []
synonyms: []
built_from:
- adra_account_dimensions
- adra_account_facts
- adra_transaction_facts
known_issues: []
proposed_fields: []
reviewed:
- superseded_by
superseded_by:
- silver.adra_account_facts
- silver.adra_account_dimensions
---

# manage_close_adra_unreconciled_accounts

> Superseded: this table is a copy of ADRA data. Answers use the source of truth `silver.adra_account_facts`, `silver.adra_account_dimensions` (decision 21 Nov 2026).

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `ACCOUNT` | string |  |  | `ACCOUNT` |
| `LEGAL_ENTITY` | string |  |  | `LEGAL_ENTITY` |
| `ENTITY_NAME` | string |  |  | `ENTITY_NAME` |
| `GL_BALANCE` | decimal |  |  | `GL_BALANCE` |
| `SUPPORTING_BALANCE` | decimal |  |  | `SUPPORTING_BALANCE` |
| `DIFFERENCE` | decimal |  |  | `DIFFERENCE` |
| `ACTION` | string |  |  | `ACTION` |
| `PERIOD_NAME` | string |  |  | `PERIOD_NAME` |
