---
name: vw_investment_analytics
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: Investment analytics from D365 general journal entries, enriched with Chart of Accounts 6-level hierarchy from dim_coa;
  covers portfolio holdings (balance sheet assets), investment returns (revenue), and investment costs (expenses); line-level
  grain for Power BI
grain: one row per ENTRY_REC_ID (one GL journal line)
primary_key:
- ENTRY_REC_ID
entity_column: LEGAL_ENTITY_CODE
period_columns:
- ACCOUNTING_DATE
- POSTING_YEAR
- POSTING_QUARTER
- POSTING_MONTH
- POSTING_YEAR_MONTH
- POSTING_MONTH_START
pii_columns: []
synonyms: []
built_from:
- fact_kpmg_general_journal_account_entries
- dim_main_accounts
- dim_coa
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed: false
---

# vw_investment_analytics

Investment analytics from D365 general journal entries, enriched with Chart of Accounts 6-level hierarchy from dim_coa; covers portfolio holdings (balance sheet assets), investment returns (revenue), and investment costs (expenses); line-level grain for Power BI

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `ENTRY_REC_ID` | string |  |  | `ENTRY_REC_ID` |
| `LEGAL_ENTITY_CODE` | string |  |  | `LEGAL_ENTITY_CODE` |
| `LEGAL_ENTITY_NAME` | string |  |  | `LEGAL_ENTITY_NAME` |
| `LEDGER_NAME` | string |  |  | `LEDGER_NAME` |
| `POSTING_LAYER` | string |  |  | `POSTING_LAYER` |
| `ACCOUNTING_DATE` | date |  |  | `ACCOUNTING_DATE` |
| `POSTING_YEAR` | int |  |  | `POSTING_YEAR` |
| `POSTING_QUARTER` | int |  |  | `POSTING_QUARTER` |
| `POSTING_QUARTER_LABEL` | string |  |  | `POSTING_QUARTER_LABEL` |
| `POSTING_MONTH` | int |  |  | `POSTING_MONTH` |
| `POSTING_MONTH_NAME` | string |  |  | `POSTING_MONTH_NAME` |
| `POSTING_YEAR_MONTH` | string |  |  | `POSTING_YEAR_MONTH` |
| `POSTING_MONTH_START` | date |  |  | `POSTING_MONTH_START` |
| `DOCUMENT_DATE` | date |  |  | `DOCUMENT_DATE` |
| `MAIN_ACCOUNT` | string |  |  | `MAIN_ACCOUNT` |
| `ACCOUNT_DESCRIPTION` | string |  |  | `ACCOUNT_DESCRIPTION` |
| `ACCOUNT_LABEL` | string |  |  | `ACCOUNT_LABEL` |
| `FINANCIAL_STATEMENT` | string |  |  | `FINANCIAL_STATEMENT` |
| `ACCOUNT_TYPE` | string |  |  | `ACCOUNT_TYPE` |
| `INVESTMENT_CATEGORY` | string |  |  | `INVESTMENT_CATEGORY` |
| `ASSET_CLASS` | string |  |  | `ASSET_CLASS` |
| `ASSET_SUBCLASS` | string |  |  | `ASSET_SUBCLASS` |
| `INVESTMENT_DETAIL_1` | string |  |  | `INVESTMENT_DETAIL_1` |
| `INVESTMENT_DETAIL_2` | string |  |  | `INVESTMENT_DETAIL_2` |
| `INVESTMENT_DOMAIN` | string |  |  | `INVESTMENT_DOMAIN` |
| `INVESTMENT_GROUP` | string |  |  | `INVESTMENT_GROUP` |
| `INVESTMENT_GROUP_SORT` | int |  |  | `INVESTMENT_GROUP_SORT` |
| `INVESTMENT_SUBTYPE` | string |  |  | `INVESTMENT_SUBTYPE` |
| `GAIN_LOSS_INDICATOR` | string |  |  | `GAIN_LOSS_INDICATOR` |
| `TAX_STATUS` | string |  |  | `TAX_STATUS` |
| `REPORTING_BASIS` | string |  |  | `REPORTING_BASIS` |
| `COA_TYPE` | string |  |  | `COA_TYPE` |
| `D365_ACCOUNT_CATEGORY` | string |  |  | `D365_ACCOUNT_CATEGORY` |
| `MAIN_ACCOUNT_TYPE` | string |  |  | `MAIN_ACCOUNT_TYPE` |
| `DEBIT_CREDIT_DEFAULT` | string |  |  | `DEBIT_CREDIT_DEFAULT` |
| `COST_CENTER` | string |  |  | `COST_CENTER` |
| `PROFIT_CENTER` | string |  |  | `PROFIT_CENTER` |
| `BUSINESS_INDICATOR` | string |  |  | `BUSINESS_INDICATOR` |
| `LINE_OF_BUSINESS` | string |  |  | `LINE_OF_BUSINESS` |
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
| `INVESTMENT_AMOUNT` | decimal |  |  | `INVESTMENT_AMOUNT` |
| `DEBIT_AMOUNT` | decimal |  |  | `DEBIT_AMOUNT` |
| `CREDIT_AMOUNT` | decimal |  |  | `CREDIT_AMOUNT` |
| `REPORTING_CURRENCY_AMOUNT` | decimal |  |  | `REPORTING_CURRENCY_AMOUNT` |
| `TRANSACTION_CURRENCY_AMOUNT` | decimal |  |  | `TRANSACTION_CURRENCY_AMOUNT` |
| `QUANTITY` | decimal |  |  | `QUANTITY` |
| `LAST_REFRESHED` | timestamp |  |  | `LAST_REFRESHED` |

## Empty columns

Empty in every row: `TAX_STATUS`, `DOCUMENT_NUMBER`. Do not filter or group on them.
