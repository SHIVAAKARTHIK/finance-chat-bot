---
name: fact_trail_balance_extractions
schema: silver
layer: silver
domain: gl
type: table
status: active
purpose: Trial balance extract per company and GL account with opening; debit; credit and closing.
grain: one row per COMPANY + GL_ACCOUNT per extract load (one account balance in one extract)
primary_key: []
entity_column: COMPANY
period_columns: []
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from: []
known_issues:
- code: duplicates
  note: 104 exact duplicate rows in the latest export (5.6%). Check duplicates at the grain before counting or summing; warn
    the user.
proposed_fields: []
reviewed: false
---

# fact_trail_balance_extractions

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `COMPANY` | string |  |  | `COMPANY` |
| `CLOSING_BALANCE` | string |  |  | `CLOSING_BALANCE` |
| `GL_ACCOUNT` | string |  |  | `GL_ACCOUNT` |
| `COST_CENTER` | string |  |  | `COST_CENTER` |
| `LOCATION` | string |  |  | `LOCATION` |
| `DEBIT` | string |  |  | `DEBIT` |
| `OPENING_BALANCE` | string |  |  | `OPENING_BALANCE` |
| `CREDIT` | string |  |  | `CREDIT` |
| `TYPE` | string |  |  | `TYPE` |
| `TB_DATES_ENUM` | string | Which copy of the balance the row is (month, quarter or year to date). Always filter one, or totals triple. |  | `TB_DATES_ENUM` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Empty columns

Empty in every row: `COST_CENTER`, `LOCATION`. Do not filter or group on them.
