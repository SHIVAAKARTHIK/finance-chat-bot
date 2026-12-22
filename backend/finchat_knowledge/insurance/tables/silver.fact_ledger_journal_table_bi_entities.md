---
name: fact_ledger_journal_table_bi_entities
schema: silver
layer: silver
domain: gl
type: table
status: active
purpose: Ledger journal table extract (posting results; journal numbers).
grain: one row per journal (key unknown)
primary_key: []
entity_column: DATA_AREA_ID
period_columns: []
pii_columns:
- REJECTED_BY
- SYS_CREATED_BY
- APPROVER
- SYS_MODIFIED_BY
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from: []
known_issues:
- code: duplicates
  note: 92 exact duplicate rows in the latest export (20.0%). Check duplicates at the grain before counting or summing; warn
    the user.
proposed_fields: []
reviewed: false
---

# fact_ledger_journal_table_bi_entities

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `DATA_AREA_ID` | string |  |  | `DATA_AREA_ID` |
| `JOURNAL_NUM` | string |  |  | `JOURNAL_NUM` |
| `REV_REC_REALLOCATION_ID` | string |  |  | `REV_REC_REALLOCATION_ID` |
| `REVERSE_ENTRY` | string |  |  | `REVERSE_ENTRY` |
| `POSTED_DATE_TIME` | string |  |  | `POSTED_DATE_TIME` |
| `SIMULATION_POSTED_IT` | string |  |  | `SIMULATION_POSTED_IT` |
| `JOURNAL_NAME` | string |  |  | `JOURNAL_NAME` |
| `OFFSET_ACCOUNT_TYPE` | string |  |  | `OFFSET_ACCOUNT_TYPE` |
| `BANK_REMITTANCE_TYPE` | string |  |  | `BANK_REMITTANCE_TYPE` |
| `REVERSE_DATE` | string |  |  | `REVERSE_DATE` |
| `RETAIL_STATEMENT_ID` | string |  |  | `RETAIL_STATEMENT_ID` |
| `JOURNAL_TYPE` | string |  |  | `JOURNAL_TYPE` |
| `JOURNAL_BALANCE` | string |  |  | `JOURNAL_BALANCE` |
| `VOUCHER_ALLOCATED_AT_POSTING` | string |  |  | `VOUCHER_ALLOCATED_AT_POSTING` |
| `EURO_TRIANGULATION` | string |  |  | `EURO_TRIANGULATION` |
| `FIN_TAG` | string |  |  | `FIN_TAG` |
| `IS_LEDGER_DIMENSION_NAME_UPDATED` | string |  |  | `IS_LEDGER_DIMENSION_NAME_UPDATED` |
| `CUST_VEND_NEG_INST_PROTEST_PROCESS` | string |  |  | `CUST_VEND_NEG_INST_PROTEST_PROCESS` |
| `REPORTING_CURRENCY_FIXED_EXCH_RATE` | string |  |  | `REPORTING_CURRENCY_FIXED_EXCH_RATE` |
| `IN_USE_BY` | string |  |  | `IN_USE_BY` |
| `OFFSET_LEDGER_DIMENSION` | string |  |  | `OFFSET_LEDGER_DIMENSION` |
| `REJECTED_BY` | string |  |  | `REJECTED_BY` |
| `ASSET_TRANSFER_TYPE_LT` | string |  |  | `ASSET_TRANSFER_TYPE_LT` |
| `EXCH_RATE` | string |  |  | `EXCH_RATE` |
| `REPORTED_AS_READY_BY` | string |  |  | `REPORTED_AS_READY_BY` |
| `POSTED` | string |  |  | `POSTED` |
| `SESSION_LOGIN_DATE_TIME` | string |  |  | `SESSION_LOGIN_DATE_TIME` |
| `SYS_CREATED_BY` | string |  |  | `SYS_CREATED_BY` |
| `DEFAULT_DIMENSION` | string |  |  | `DEFAULT_DIMENSION` |
| `JOURNAL_TOTAL_DEBIT` | string |  |  | `JOURNAL_TOTAL_DEBIT` |
| `PARENT_JOURNAL_NUM` | string |  |  | `PARENT_JOURNAL_NUM` |
| `NUMBER_SEQUENCE_TABLE` | string |  |  | `NUMBER_SEQUENCE_TABLE` |
| `JOURNAL_TOTAL_OFFSET_BALANCE` | string |  |  | `JOURNAL_TOTAL_OFFSET_BALANCE` |
| `BANK_TRANS_SUMMARIZATION_ENABLED` | string |  |  | `BANK_TRANS_SUMMARIZATION_ENABLED` |
| `PROTEST_SETTLED_BILL` | string |  |  | `PROTEST_SETTLED_BILL` |
| `REMOVE_LINE_AFTER_POSTING` | string |  |  | `REMOVE_LINE_AFTER_POSTING` |
| `DOCUMENT_NUM` | string |  |  | `DOCUMENT_NUM` |
| `LEDGER_JOURNAL_INCL_TAX` | string |  |  | `LEDGER_JOURNAL_INCL_TAX` |
| `ASSET_LEASE_PROCESS_ID` | string |  |  | `ASSET_LEASE_PROCESS_ID` |
| `ORIGINAL_COMPANY` | string |  |  | `ORIGINAL_COMPANY` |
| `APPROVER` | string |  |  | `APPROVER` |
| `WORKFLOW_APPROVAL_STATUS` | string |  |  | `WORKFLOW_APPROVAL_STATUS` |
| `NAME` | string |  |  | `NAME` |
| `BANK_TRANS_SUMMARIZATION_CRITERIA` | string |  |  | `BANK_TRANS_SUMMARIZATION_CRITERIA` |
| `REPORTING_CURRENCY_EXCH_RATE` | string |  |  | `REPORTING_CURRENCY_EXCH_RATE` |
| `NUM_OF_LINES` | string |  |  | `NUM_OF_LINES` |
| `ORIGINAL_JOURNAL_NUM` | string |  |  | `ORIGINAL_JOURNAL_NUM` |
| `LINES_LIMIT_BEFORE_DISTRIBUTION` | string |  |  | `LINES_LIMIT_BEFORE_DISTRIBUTION` |
| `TAX_OBLIGATION_COMPANY` | string |  |  | `TAX_OBLIGATION_COMPANY` |
| `PAYMENTS_GENERATED_IT` | string |  |  | `PAYMENTS_GENERATED_IT` |
| `SYS_DATA_AREA_ID` | string |  |  | `SYS_DATA_AREA_ID` |
| `USER_BLOCK_ID` | string |  |  | `USER_BLOCK_ID` |
| `SYSTEM_BLOCKED` | string |  |  | `SYSTEM_BLOCKED` |
| `JOURNAL_TOTAL_CREDIT_REPORTING_CURRENCY` | string |  |  | `JOURNAL_TOTAL_CREDIT_REPORTING_CURRENCY` |
| `LOG` | string |  |  | `LOG` |
| `GROUP_BLOCK_ID` | string |  |  | `GROUP_BLOCK_ID` |
| `SYS_REC_VERSION` | string |  |  | `SYS_REC_VERSION` |
| `JOURNAL_TOTAL_DEBIT_REPORTING_CURRENCY` | string |  |  | `JOURNAL_TOTAL_DEBIT_REPORTING_CURRENCY` |
| `JOURNAL_TOTAL_CREDIT` | string |  |  | `JOURNAL_TOTAL_CREDIT` |
| `SOURCE_KEY` | string |  |  | `SOURCE_KEY` |
| `SYSTEM_BLOCKED_REASON` | string |  |  | `SYSTEM_BLOCKED_REASON` |
| `BANK_ACCOUNT_ID` | string |  |  | `BANK_ACCOUNT_ID` |
| `END_BALANCE` | string |  |  | `END_BALANCE` |
| `OVERRIDE_SALES_TAX` | string |  |  | `OVERRIDE_SALES_TAX` |
| `OFFSET_LEDGER_DIMENSION_VALUES_JSON` | string |  |  | `OFFSET_LEDGER_DIMENSION_VALUES_JSON` |
| `EXCHRATE_SECONDARY` | string |  |  | `EXCHRATE_SECONDARY` |
| `FIXED_OFFSET_ACCOUNT` | string |  |  | `FIXED_OFFSET_ACCOUNT` |
| `REPORTING_CURRENCY_EXCH_RATE_SECONDARY` | string |  |  | `REPORTING_CURRENCY_EXCH_RATE_SECONDARY` |
| `FIXED_EXCH_RATE` | string |  |  | `FIXED_EXCH_RATE` |
| `CURRENCY_CODE` | string |  |  | `CURRENCY_CODE` |
| `DETAIL_SUMMARY_POSTING` | string |  |  | `DETAIL_SUMMARY_POSTING` |
| `DELAY_TAX_CALCULATION` | string |  |  | `DELAY_TAX_CALCULATION` |
| `SYS_MODIFIED_BY` | string |  |  | `SYS_MODIFIED_BY` |
| `SESSION_ID` | string |  |  | `SESSION_ID` |
| `INTEGRATION_KEY` | string |  |  | `INTEGRATION_KEY` |
| `IS_ADJUSTMENT_JOURNAL` | string |  |  | `IS_ADJUSTMENT_JOURNAL` |
| `CURRENT_OPERATIONS_TAX` | string |  |  | `CURRENT_OPERATIONS_TAX` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Empty columns

Empty in every row: `REPORTED_AS_READY_BY`, `DOCUMENT_NUM`, `USER_BLOCK_ID`, `GROUP_BLOCK_ID`, `BANK_ACCOUNT_ID`, `OFFSET_LEDGER_DIMENSION_VALUES_JSON`, `CURRENCY_CODE`, `INTEGRATION_KEY`. Do not filter or group on them.
