---
name: vw_expense_analysis_gl
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: 'Monthly expense summary for Power BI expense analysis. Source: gold.vw_fact_kpmg_general_journals_entries filtered
  to 5-series (expense) main accounts, enriched with lakehouse_hsbc.mdm_ind_pc_insurance.coa_mdm hierarchy and silver.dim_companies
  entity names. Grain: month x entity x account x cost center x profit center x business indicator x LOB x journal category.
  Amounts in accounting currency, debit positive.'
grain: one row per month; entity; account; cost center; profit center; business indicator; LOB and journal category
primary_key:
- MONTH_START_DATE
- ENTITY_ID
- MAIN_ACCOUNT
- COST_CENTER
- PROFIT_CENTER
- BUSINESS_INDICATOR
- LOB
- JOURNAL_CATEGORY
entity_column: ENTITY_ID
period_columns:
- MONTH_START_DATE
- MONTH_END_DATE
- FISCAL_YEAR
- FISCAL_QUARTER
- FISCAL_MONTH
- YEAR_MONTH
pii_columns: []
synonyms: []
built_from:
- fact_kpmg_general_journal_account_entries
- dim_companies
- dim_main_accounts
known_issues: []
proposed_fields: []
reviewed: false
---

# vw_expense_analysis_gl

Monthly expense summary for Power BI expense analysis. Source: gold.vw_fact_kpmg_general_journals_entries filtered to 5-series (expense) main accounts, enriched with lakehouse_hsbc.mdm_ind_pc_insurance.coa_mdm hierarchy and silver.dim_companies entity names. Grain: month x entity x account x cost center x profit center x business indicator x LOB x journal category. Amounts in accounting currency, debit positive.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `MONTH_START_DATE` | date |  |  | `MONTH_START_DATE` |
| `MONTH_END_DATE` | date |  |  | `MONTH_END_DATE` |
| `FISCAL_YEAR` | int |  |  | `FISCAL_YEAR` |
| `FISCAL_QUARTER` | int |  |  | `FISCAL_QUARTER` |
| `FISCAL_MONTH` | int |  |  | `FISCAL_MONTH` |
| `YEAR_MONTH` | string |  |  | `YEAR_MONTH` |
| `ENTITY_ID` | string |  |  | `ENTITY_ID` |
| `ENTITY_NAME` | string |  |  | `ENTITY_NAME` |
| `MAIN_ACCOUNT` | string |  |  | `MAIN_ACCOUNT` |
| `ACCOUNT_NAME` | string |  |  | `ACCOUNT_NAME` |
| `IS_COA_MAPPED` | string |  |  | `IS_COA_MAPPED` |
| `STAT_OR_MGA` | string |  |  | `STAT_OR_MGA` |
| `EXPENSE_CATEGORY` | string |  |  | `EXPENSE_CATEGORY` |
| `EXPENSE_SUBCATEGORY` | string |  |  | `EXPENSE_SUBCATEGORY` |
| `EXPENSE_DETAIL_L4` | string |  |  | `EXPENSE_DETAIL_L4` |
| `EXPENSE_DETAIL_L5` | string |  |  | `EXPENSE_DETAIL_L5` |
| `EXPENSE_DETAIL_L6` | string |  |  | `EXPENSE_DETAIL_L6` |
| `COST_CENTER` | string |  |  | `COST_CENTER` |
| `PROFIT_CENTER` | string |  |  | `PROFIT_CENTER` |
| `BUSINESS_INDICATOR` | string |  |  | `BUSINESS_INDICATOR` |
| `LOB` | string |  |  | `LOB` |
| `JOURNAL_CATEGORY` | string |  |  | `JOURNAL_CATEGORY` |
| `CURRENCY_CODE` | string |  |  | `CURRENCY_CODE` |
| `EXPENSE_AMOUNT` | decimal |  |  | `EXPENSE_AMOUNT` |
| `DEBIT_AMOUNT` | decimal |  |  | `DEBIT_AMOUNT` |
| `CREDIT_AMOUNT` | decimal |  |  | `CREDIT_AMOUNT` |
| `LINE_COUNT` | long |  |  | `LINE_COUNT` |
| `VOUCHER_COUNT` | long |  |  | `VOUCHER_COUNT` |
