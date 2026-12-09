---
name: vw_commissions_analysis
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: 'Commission analysis for Power BI. Source: gold.fact_journal_entry_subledger_summary_balance (monthly MTD/QTD/YTD/LTD)
  + gold.dim_coa. Commission accounts are identified dynamically from dim_coa (name/Level 2-6 contains commission or brokerage);
  accounts 521100-521399 missing from dim_coa are kept with IN_COA = false. COMMISSION_SCOPE = Commission Account | Commission-Related
  Event (non-commission accounts carrying commission/brokerage business events; these offset the commission accounts). *_AMOUNT
  = ledger sign (debit +); *_AMOUNT_NATURAL = sign flipped for Revenue/Liability.'
grain: one row per period; entity; account; commission scope and business dimensions
primary_key:
- PERIOD_KEY
- LEGAL_ENTITY_CODE
- ACCOUNT_NUMBER
- COMMISSION_SCOPE
- BUSINESS_EVENT
- PROFIT_CENTER
- COST_CENTER
- LOB
entity_column: LEGAL_ENTITY_CODE
period_columns:
- PERIOD_KEY
- PERIOD_END_DATE
- POSTING_YEAR
- POSTING_QUARTER
- POSTING_MONTH
pii_columns: []
synonyms: []
built_from:
- fact_journal_entry_subledger_summary_balance
- dim_coa
known_issues: []
proposed_fields: []
reviewed: false
---

# vw_commissions_analysis

Commission analysis for Power BI. Source: gold.fact_journal_entry_subledger_summary_balance (monthly MTD/QTD/YTD/LTD) + gold.dim_coa. Commission accounts are identified dynamically from dim_coa (name/Level 2-6 contains commission or brokerage); accounts 521100-521399 missing from dim_coa are kept with IN_COA = false. COMMISSION_SCOPE = Commission Account | Commission-Related Event (non-commission accounts carrying commission/brokerage business events; these offset the commission accounts). *_AMOUNT = ledger sign (debit +); *_AMOUNT_NATURAL = sign flipped for Revenue/Liability.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `POSTING_YEAR` | int |  |  | `POSTING_YEAR` |
| `POSTING_QUARTER` | int |  |  | `POSTING_QUARTER` |
| `POSTING_MONTH` | int |  |  | `POSTING_MONTH` |
| `PERIOD_KEY` | int |  |  | `PERIOD_KEY` |
| `PERIOD_END_DATE` | date |  |  | `PERIOD_END_DATE` |
| `PERIOD_LABEL` | string |  |  | `PERIOD_LABEL` |
| `LEGAL_ENTITY_CODE` | string |  |  | `LEGAL_ENTITY_CODE` |
| `ACCOUNT_NUMBER` | string |  |  | `ACCOUNT_NUMBER` |
| `ACCOUNT_NAME` | string |  |  | `ACCOUNT_NAME` |
| `ACCOUNT_DISPLAY` | string |  |  | `ACCOUNT_DISPLAY` |
| `IN_COA` | boolean |  |  | `IN_COA` |
| `STAT_OR_MGA` | string |  |  | `STAT_OR_MGA` |
| `ACCOUNT_TYPE` | string |  |  | `ACCOUNT_TYPE` |
| `FINANCIAL_STATEMENT` | string |  |  | `FINANCIAL_STATEMENT` |
| `COA_LEVEL_1` | string |  |  | `COA_LEVEL_1` |
| `COA_LEVEL_2` | string |  |  | `COA_LEVEL_2` |
| `COA_LEVEL_3` | string |  |  | `COA_LEVEL_3` |
| `COA_LEVEL_4` | string |  |  | `COA_LEVEL_4` |
| `COA_LEVEL_5` | string |  |  | `COA_LEVEL_5` |
| `COA_LEVEL_6` | string |  |  | `COA_LEVEL_6` |
| `COMMISSION_SCOPE` | string |  |  | `COMMISSION_SCOPE` |
| `IS_COMMISSION_ACCOUNT` | boolean |  |  | `IS_COMMISSION_ACCOUNT` |
| `COMMISSION_GROUP` | string |  |  | `COMMISSION_GROUP` |
| `COMMISSION_GROUP_SORT` | int |  |  | `COMMISSION_GROUP_SORT` |
| `COMMISSION_TYPE` | string |  |  | `COMMISSION_TYPE` |
| `BUSINESS_TYPE` | string |  |  | `BUSINESS_TYPE` |
| `PROFIT_CENTER` | string |  |  | `PROFIT_CENTER` |
| `COST_CENTER` | string |  |  | `COST_CENTER` |
| `LOB` | string |  |  | `LOB` |
| `ASLOB` | string |  |  | `ASLOB` |
| `BUSINESS_INDICATOR` | string |  |  | `BUSINESS_INDICATOR` |
| `BUSINESS_EVENT` | string |  |  | `BUSINESS_EVENT` |
| `POSTING_LAYER` | string |  |  | `POSTING_LAYER` |
| `INTERCOMPANY` | string |  |  | `INTERCOMPANY` |
| `CAT_CODE` | string |  |  | `CAT_CODE` |
| `STATE` | string |  |  | `STATE` |
| `TREATY_BUSINESS_TYPE` | string |  |  | `TREATY_BUSINESS_TYPE` |
| `PARENT_ENTITY` | string |  |  | `PARENT_ENTITY` |
| `REINSURER_ID` | string |  |  | `REINSURER_ID` |
| `ACCIDENT_YEAR` | string |  |  | `ACCIDENT_YEAR` |
| `TAX_YEAR` | string |  |  | `TAX_YEAR` |
| `CATEGORIES` | string |  |  | `CATEGORIES` |
| `SUBLINE_TYPE` | string |  |  | `SUBLINE_TYPE` |
| `SOURCE_SYSTEM` | string |  |  | `SOURCE_SYSTEM` |
| `SOURCE_TYPE` | string |  |  | `SOURCE_TYPE` |
| `MTD_AMOUNT` | decimal |  |  | `MTD_AMOUNT` |
| `QTD_AMOUNT` | decimal |  |  | `QTD_AMOUNT` |
| `YTD_AMOUNT` | decimal |  |  | `YTD_AMOUNT` |
| `LTD_AMOUNT` | decimal |  |  | `LTD_AMOUNT` |
| `MTD_AMOUNT_NATURAL` | decimal |  |  | `MTD_AMOUNT_NATURAL` |
| `QTD_AMOUNT_NATURAL` | decimal |  |  | `QTD_AMOUNT_NATURAL` |
| `YTD_AMOUNT_NATURAL` | decimal |  |  | `YTD_AMOUNT_NATURAL` |
| `LTD_AMOUNT_NATURAL` | decimal |  |  | `LTD_AMOUNT_NATURAL` |
