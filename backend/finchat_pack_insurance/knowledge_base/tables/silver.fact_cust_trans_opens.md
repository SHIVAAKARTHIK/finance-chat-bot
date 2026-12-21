---
name: fact_cust_trans_opens
schema: silver
layer: silver
domain: ar
type: table
status: active
purpose: Open customer transactions (unsettled customer balances).
grain: one row per DATA_AREA_ID (one open customer transaction; table has only 1 row)
primary_key:
- DATA_AREA_ID
entity_column: DATA_AREA_ID
period_columns: []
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

# fact_cust_trans_opens

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `DATA_AREA_ID` | string | Company code. |  | `DATA_AREA_ID` |
| `SYS_REC_ID` | string |  |  | `SYS_REC_ID` |
| `TDS_AMOUNT_IN` | string |  |  | `TDS_AMOUNT_IN` |
| `ACCOUNT_NUM` | string | Customer account. |  | `ACCOUNT_NUM` |
| `USE_CASH_DISC` | string |  |  | `USE_CASH_DISC` |
| `SETTLED_TOTAL_AMOUNT_IN` | string |  |  | `SETTLED_TOTAL_AMOUNT_IN` |
| `SETTLED_LINE_PERCENT_IN` | string |  |  | `SETTLED_LINE_PERCENT_IN` |
| `SYS_DATA_AREA_ID` | string |  |  | `SYS_DATA_AREA_ID` |
| `TAX_WITHHOLD_AMOUNT_ORIGIN_IN` | string |  |  | `TAX_WITHHOLD_AMOUNT_ORIGIN_IN` |
| `COLLECTION_LETTER_CODE` | string | Reminder level reached. |  | `COLLECTION_LETTER_CODE` |
| `LAST_INTEREST_DATE` | string |  |  | `LAST_INTEREST_DATE` |
| `EXCH_ADJ_UNREALIZED` | string |  |  | `EXCH_ADJ_UNREALIZED` |
| `REPORTING_CURRENCY_AMOUNT` | string | Open amount in reporting currency. Text number: cast before adding or comparing. |  | `REPORTING_CURRENCY_AMOUNT` |
| `CASH_DISC_DATE` | string | Last date for the early payment discount. Text date: cast the first ten characters; 1900-01-01 means empty. |  | `CASH_DISC_DATE` |
| `FINE_AMOUNT_PAYM_CUR_BR` | string |  |  | `FINE_AMOUNT_PAYM_CUR_BR` |
| `TRANS_DATE` | string | Transaction date. Text date: cast the first ten characters; 1900-01-01 means empty. |  | `TRANS_DATE` |
| `REF_REC_ID` | string | Link to the customer transaction. |  | `REF_REC_ID` |
| `POSSIBLE_CASH_DISC` | string | Discount the customer can still take. Text number: cast before adding or comparing. |  | `POSSIBLE_CASH_DISC` |
| `FINE_AMOUNT_BR` | string |  |  | `FINE_AMOUNT_BR` |
| `AMOUNT_CUR` | string | Open receivable in transaction currency. Text number: cast before adding or comparing. |  | `AMOUNT_CUR` |
| `COLLECTION_LETTER` | string |  |  | `COLLECTION_LETTER` |
| `INTEREST_AMOUNT_BR` | string |  |  | `INTEREST_AMOUNT_BR` |
| `COV_STATUS` | string |  |  | `COV_STATUS` |
| `BANK_DISC_NOTICE_DEADLINE` | string |  |  | `BANK_DISC_NOTICE_DEADLINE` |
| `AMOUNT_MST` | string | Open receivable in company currency; invoices positive, credit notes and unapplied payments negative. Text number: cast before adding or comparing. |  | `AMOUNT_MST` |
| `SETTLEMENT_PRIORITY_CASH_DISC_DATE` | string |  |  | `SETTLEMENT_PRIORITY_CASH_DISC_DATE` |
| `DUE_DATE` | string | Due date; use it for overdue and ageing. Text date: cast the first ten characters; 1900-01-01 means empty. |  | `DUE_DATE` |
| `EXCH_ADJ_UNREALIZED_REPORTING` | string |  |  | `EXCH_ADJ_UNREALIZED_REPORTING` |
| `INTEREST_CODE_BR` | string |  |  | `INTEREST_CODE_BR` |
| `FINE_CODE_BR` | string |  |  | `FINE_CODE_BR` |
| `INTEREST_AMOUNT_PAYM_CUR_BR` | string |  |  | `INTEREST_AMOUNT_PAYM_CUR_BR` |
| `TCS_AMOUNT_IN` | string |  |  | `TCS_AMOUNT_IN` |
| `TAX_DISTRIBUTION` | string |  |  | `TAX_DISTRIBUTION` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Empty columns

Empty in every row: `INTEREST_CODE_BR`, `FINE_CODE_BR`. Do not filter or group on them.
