---
name: fact_kpmg_vend_payment_bi_vend_trans_open
schema: silver
layer: silver
domain: ap
type: table
status: active
purpose: Open vendor transactions (unpaid invoices) with due dates.
grain: one row per REF_REC_ID (one open vendor invoice)
primary_key:
- REF_REC_ID
entity_column: DATA_AREA_ID
period_columns:
- DUE_DATE
- TRANS_DATE
- CASH_DISC_DATE
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from: []
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed: false
---

# fact_kpmg_vend_payment_bi_vend_trans_open

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `DATA_AREA_ID` | string | Company code. |  | `DATA_AREA_ID` |
| `REF_REC_ID` | string | Link to the supplier transaction. |  | `REF_REC_ID` |
| `INVOICE` | string | Invoice number of the open item; one invoice can have several items. |  | `INVOICE` |
| `AMOUNT_CUR` | string | Open amount in transaction currency, stored negative. Text number: cast before adding or comparing. |  | `AMOUNT_CUR` |
| `DUE_DATE` | string | Due date. Text date: cast the first ten characters; 1900-01-01 means empty. |  | `DUE_DATE` |
| `CASH_DISC_DATE` | string | Last date for an early payment discount. Text date: cast the first ten characters; 1900-01-01 means empty. |  | `CASH_DISC_DATE` |
| `AMOUNT_MST` | string | Open amount in company currency, stored negative (owed): use -SUM to show what is owed. Text number: cast before adding or comparing. |  | `AMOUNT_MST` |
| `ACCOUNT_NUM` | string | Supplier account. |  | `ACCOUNT_NUM` |
| `TRANS_DATE` | string | Posting date. Text date: cast the first ten characters; 1900-01-01 means empty. |  | `TRANS_DATE` |
| `CASH_DISC_AMOUNT_CUR` | string |  |  | `CASH_DISC_AMOUNT_CUR` |
| `CASH_DISC_CALCULATION_DATE` | string |  |  | `CASH_DISC_CALCULATION_DATE` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
