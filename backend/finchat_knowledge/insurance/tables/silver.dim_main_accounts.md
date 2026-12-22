---
name: dim_main_accounts
schema: silver
layer: silver
domain: gl
type: table
status: active
purpose: 'Chart of accounts: main accounts with type and name.'
grain: one row per MAIN_ACCOUNT_REC_ID (one main account in a chart)
primary_key:
- MAIN_ACCOUNT_REC_ID
entity_column: null
period_columns: []
pii_columns:
- USER_NAME
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from: []
known_issues:
- code: empty_column
  note: SRU_CODE all null
proposed_fields:
- grain
- primary_key
reviewed: false
---

# dim_main_accounts

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `CHART_OF_ACCOUNTS` | string |  |  | `CHART_OF_ACCOUNTS` |
| `MAIN_ACCOUNT_ID` | string | Account number; join key to ledger entries. Keep as text. |  | `MAIN_ACCOUNT_ID` |
| `MAIN_ACCOUNT_REC_ID` | string |  |  | `MAIN_ACCOUNT_REC_ID` |
| `SRU_CODE` | string |  |  | `SRU_CODE` |
| `MAIN_ACCOUNT_TYPE` | string | Asset and Expense are normally debits; Liability, Equity and Revenue normally credits (flip the sign to present them). |  | `MAIN_ACCOUNT_TYPE` |
| `NAME` | string | Account name. |  | `NAME` |
| `REPORTING_EXCHANGE_ADJUSTMENT_RATE_TYPE` | string |  |  | `REPORTING_EXCHANGE_ADJUSTMENT_RATE_TYPE` |
| `USER_NAME` | string |  |  | `USER_NAME` |
| `CLOSING` | string |  |  | `CLOSING` |
| `ACCOUNT_CATEGORY_DESCRIPTION` | string | Description of the category. |  | `ACCOUNT_CATEGORY_DESCRIPTION` |
| `FOREIGN_CURRENCY_REVALUATION` | string |  |  | `FOREIGN_CURRENCY_REVALUATION` |
| `INFLATION_ADJUSTMENT` | string |  |  | `INFLATION_ADJUSTMENT` |
| `OFFSET_ACCOUNT_DISPLAY_VALUE` | string |  |  | `OFFSET_ACCOUNT_DISPLAY_VALUE` |
| `PARENT_MAIN_ACCOUNT_ID` | string | Parent account. |  | `PARENT_MAIN_ACCOUNT_ID` |
| `FINANCIAL_REPORTING_CURRENCY_TRANSLATION_TYPE` | string |  |  | `FINANCIAL_REPORTING_CURRENCY_TRANSLATION_TYPE` |
| `DEFAULT_CURRENCY` | string |  |  | `DEFAULT_CURRENCY` |
| `DEBIT_CREDIT_DEFAULT` | string | Not filled; do not use it to work out the sign. |  | `DEBIT_CREDIT_DEFAULT` |
| `ACTIVE_TO` | string |  |  | `ACTIVE_TO` |
| `MANDATORY_PAYMENT_REFERENCE` | string |  |  | `MANDATORY_PAYMENT_REFERENCE` |
| `MONETARY` | string |  |  | `MONETARY` |
| `BALANCE_CONTROL` | string |  |  | `BALANCE_CONTROL` |
| `OPENING_ACCOUNT_ID` | string |  |  | `OPENING_ACCOUNT_ID` |
| `VALIDATE_POSTING_TYPE` | string |  |  | `VALIDATE_POSTING_TYPE` |
| `REPOMO_TYPE` | string |  |  | `REPOMO_TYPE` |
| `EXCHANGE_ADJUSTMENT_RATE_TYPE` | string |  |  | `EXCHANGE_ADJUSTMENT_RATE_TYPE` |
| `IS_SUSPENDED` | string |  |  | `IS_SUSPENDED` |
| `ADJUSTMENT_METHOD` | string |  |  | `ADJUSTMENT_METHOD` |
| `POSTING_TYPE` | string |  |  | `POSTING_TYPE` |
| `CHART_OF_ACCOUNTS_REC_ID` | string |  |  | `CHART_OF_ACCOUNTS_REC_ID` |
| `VALIDATE_CURRENCY` | string |  |  | `VALIDATE_CURRENCY` |
| `MAIN_ACCOUNT_CATEGORY` | string | Category code used by reports; mixed case, so compare with upper() on both sides. |  | `MAIN_ACCOUNT_CATEGORY` |
| `REPORTING_ACCOUNT_TYPE` | string |  |  | `REPORTING_ACCOUNT_TYPE` |
| `FINANCIAL_REPORTING_EXCHANGE_RATE_TYPE` | string |  |  | `FINANCIAL_REPORTING_EXCHANGE_RATE_TYPE` |
| `DEFAULT_CONSOLIDATION_ACCOUNT` | string |  |  | `DEFAULT_CONSOLIDATION_ACCOUNT` |
| `DO_NOT_ALLOW_MANUAL_ENTRY` | string |  |  | `DO_NOT_ALLOW_MANUAL_ENTRY` |
| `DEBIT_CREDIT_REQUIREMENT` | string |  |  | `DEBIT_CREDIT_REQUIREMENT` |
| `VALIDATE_USER` | string |  |  | `VALIDATE_USER` |
| `ACTIVE_FROM` | string |  |  | `ACTIVE_FROM` |
| `NATURE_CODE_BR` | string |  |  | `NATURE_CODE_BR` |
| `INCOME_STATEMENT_CATEGORY` | string |  |  | `INCOME_STATEMENT_CATEGORY` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Empty columns

Empty in every row: `SRU_CODE`, `REPORTING_EXCHANGE_ADJUSTMENT_RATE_TYPE`, `USER_NAME`, `OFFSET_ACCOUNT_DISPLAY_VALUE`, `PARENT_MAIN_ACCOUNT_ID`, `OPENING_ACCOUNT_ID`, `EXCHANGE_ADJUSTMENT_RATE_TYPE`, `FINANCIAL_REPORTING_EXCHANGE_RATE_TYPE`, `DEFAULT_CONSOLIDATION_ACCOUNT`, `INCOME_STATEMENT_CATEGORY`. Do not filter or group on them.
