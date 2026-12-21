---
name: vw_income_statement
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: Income statement (P&L) at GL journal-line grain. Revenue (4xxxxx) and Expense (5xxxxx) accounts mapped to the CoA
  MDM hierarchy (lakehouse_hsbc.mdm_ind_pc_insurance.coa_mdm) with standard IS line structure, sort orders, Direct/Assumed/Ceded
  split, KPI components (loss/expense/combined ratio) and sign-normalised amounts. Built for Power BI.
grain: one row per ENTRY_REC_ID (one GL journal line)
primary_key:
- ENTRY_REC_ID
entity_column: LEGAL_ENTITY_CODE
period_columns:
- ACCOUNTING_DATE
- FISCAL_YEAR
- FISCAL_QUARTER
- FISCAL_YEAR_QUARTER
- FISCAL_MONTH
- FISCAL_YEAR_MONTH
- FISCAL_PERIOD_KEY
- PERIOD_START_DATE
- PERIOD_END_DATE
pii_columns: []
synonyms: []
built_from:
- fact_kpmg_general_journal_account_entries
- dim_main_accounts
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed: false
---

# vw_income_statement

Income statement (P&L) at GL journal-line grain. Revenue (4xxxxx) and Expense (5xxxxx) accounts mapped to the CoA MDM hierarchy (lakehouse_hsbc.mdm_ind_pc_insurance.coa_mdm) with standard IS line structure, sort orders, Direct/Assumed/Ceded split, KPI components (loss/expense/combined ratio) and sign-normalised amounts. Built for Power BI.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `ENTRY_REC_ID` | string |  |  | `ENTRY_REC_ID` |
| `LEGAL_ENTITY_CODE` | string |  |  | `LEGAL_ENTITY_CODE` |
| `LEGAL_ENTITY_NAME` | string |  |  | `LEGAL_ENTITY_NAME` |
| `LEDGER_NAME` | string |  |  | `LEDGER_NAME` |
| `POSTING_LAYER` | string |  |  | `POSTING_LAYER` |
| `ACCOUNTING_DATE` | date |  |  | `ACCOUNTING_DATE` |
| `FISCAL_YEAR` | int |  |  | `FISCAL_YEAR` |
| `FISCAL_QUARTER` | int |  |  | `FISCAL_QUARTER` |
| `FISCAL_YEAR_QUARTER` | string |  |  | `FISCAL_YEAR_QUARTER` |
| `FISCAL_MONTH` | int |  |  | `FISCAL_MONTH` |
| `FISCAL_MONTH_NAME` | string |  |  | `FISCAL_MONTH_NAME` |
| `FISCAL_YEAR_MONTH` | string |  |  | `FISCAL_YEAR_MONTH` |
| `FISCAL_PERIOD_KEY` | int |  |  | `FISCAL_PERIOD_KEY` |
| `PERIOD_START_DATE` | date |  |  | `PERIOD_START_DATE` |
| `PERIOD_END_DATE` | date |  |  | `PERIOD_END_DATE` |
| `DOCUMENT_DATE` | date |  |  | `DOCUMENT_DATE` |
| `AS_OF_DATE` | date |  |  | `AS_OF_DATE` |
| `RELATIVE_YEAR` | int |  |  | `RELATIVE_YEAR` |
| `YEAR_COMPARISON` | string |  |  | `YEAR_COMPARISON` |
| `IS_YTD_COMPARABLE` | boolean |  |  | `IS_YTD_COMPARABLE` |
| `IS_MTD_COMPARABLE` | boolean |  |  | `IS_MTD_COMPARABLE` |
| `MAIN_ACCOUNT` | string |  |  | `MAIN_ACCOUNT` |
| `ACCOUNT_NAME` | string |  |  | `ACCOUNT_NAME` |
| `ACCOUNT_LABEL` | string |  |  | `ACCOUNT_LABEL` |
| `STAT_OR_MGA` | string |  |  | `STAT_OR_MGA` |
| `REPORTING_BASIS` | string |  |  | `REPORTING_BASIS` |
| `COA_MAPPING_STATUS` | string |  |  | `COA_MAPPING_STATUS` |
| `COA_LEVEL_0` | string |  |  | `COA_LEVEL_0` |
| `COA_LEVEL_1` | string |  |  | `COA_LEVEL_1` |
| `COA_LEVEL_2` | string |  |  | `COA_LEVEL_2` |
| `COA_LEVEL_3` | string |  |  | `COA_LEVEL_3` |
| `COA_LEVEL_4` | string |  |  | `COA_LEVEL_4` |
| `COA_LEVEL_5` | string |  |  | `COA_LEVEL_5` |
| `COA_LEVEL_6` | string |  |  | `COA_LEVEL_6` |
| `IS_SECTION` | string |  |  | `IS_SECTION` |
| `IS_SECTION_SORT` | int |  |  | `IS_SECTION_SORT` |
| `IS_LINE` | string |  |  | `IS_LINE` |
| `IS_LINE_SORT` | int |  |  | `IS_LINE_SORT` |
| `IS_SUB_LINE` | string |  |  | `IS_SUB_LINE` |
| `BUSINESS_TYPE` | string |  |  | `BUSINESS_TYPE` |
| `PREMIUM_COMPONENT` | string |  |  | `PREMIUM_COMPONENT` |
| `KPI_COMPONENT` | string |  |  | `KPI_COMPONENT` |
| `IS_UNDERWRITING_ITEM` | boolean |  |  | `IS_UNDERWRITING_ITEM` |
| `IS_INVESTMENT_ITEM` | boolean |  |  | `IS_INVESTMENT_ITEM` |
| `IS_PRE_TAX_ITEM` | boolean |  |  | `IS_PRE_TAX_ITEM` |
| `COST_CENTER` | string |  |  | `COST_CENTER` |
| `PROFIT_CENTER` | string |  |  | `PROFIT_CENTER` |
| `BUSINESS_INDICATOR` | string |  |  | `BUSINESS_INDICATOR` |
| `LINE_OF_BUSINESS` | string |  |  | `LINE_OF_BUSINESS` |
| `FINANCIAL_DIMENSIONS` | string |  |  | `FINANCIAL_DIMENSIONS` |
| `LEDGER_ACCOUNT` | string |  |  | `LEDGER_ACCOUNT` |
| `JOURNAL_NUMBER` | string |  |  | `JOURNAL_NUMBER` |
| `VOUCHER` | string |  |  | `VOUCHER` |
| `DOCUMENT_NUMBER` | string |  |  | `DOCUMENT_NUMBER` |
| `LINE_DESCRIPTION` | string |  |  | `LINE_DESCRIPTION` |
| `JOURNAL_CATEGORY` | string |  |  | `JOURNAL_CATEGORY` |
| `POSTING_TYPE` | string |  |  | `POSTING_TYPE` |
| `SOURCE_SYSTEM` | string |  |  | `SOURCE_SYSTEM` |
| `IS_CREDIT` | string |  |  | `IS_CREDIT` |
| `IS_CORRECTION` | string |  |  | `IS_CORRECTION` |
| `TRANSACTION_CURRENCY_CODE` | string |  |  | `TRANSACTION_CURRENCY_CODE` |
| `GL_AMOUNT` | decimal |  |  | `GL_AMOUNT` |
| `PL_AMOUNT` | decimal |  |  | `PL_AMOUNT` |
| `REPORT_AMOUNT` | decimal |  |  | `REPORT_AMOUNT` |
| `DEBIT_AMOUNT` | decimal |  |  | `DEBIT_AMOUNT` |
| `CREDIT_AMOUNT` | decimal |  |  | `CREDIT_AMOUNT` |
| `CY_PL_AMOUNT` | decimal |  |  | `CY_PL_AMOUNT` |
| `PY_PL_AMOUNT` | decimal |  |  | `PY_PL_AMOUNT` |
| `CY_REPORT_AMOUNT` | decimal |  |  | `CY_REPORT_AMOUNT` |
| `PY_REPORT_AMOUNT` | decimal |  |  | `PY_REPORT_AMOUNT` |
| `PL_AMOUNT_REPORTING_CCY` | decimal |  |  | `PL_AMOUNT_REPORTING_CCY` |
| `REPORTING_CURRENCY_AMOUNT` | decimal |  |  | `REPORTING_CURRENCY_AMOUNT` |
| `TRANSACTION_CURRENCY_AMOUNT` | decimal |  |  | `TRANSACTION_CURRENCY_AMOUNT` |
| `QUANTITY` | decimal |  |  | `QUANTITY` |
| `LAST_REFRESHED` | timestamp |  |  | `LAST_REFRESHED` |

## Empty columns

Empty in every row: `DOCUMENT_NUMBER`. Do not filter or group on them.
