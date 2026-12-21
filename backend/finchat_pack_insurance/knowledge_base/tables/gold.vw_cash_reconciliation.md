---
name: vw_cash_reconciliation
schema: gold
layer: gold
domain: cash
type: view
status: active
purpose: Cash reconciliation between Fynapse SLR journals and the general ledger, by entity, month, cash account and ledger
  dimensions
grain: one row per entity; posting month; account and ledger-dimension combination
primary_key:
- ENTITY
- POSTING_MONTH
- MAIN_ACCOUNT
- LEDGER_ACCOUNT
- COST_CENTER
- PROFIT_CENTER
- BUSINESS_INDICATOR
- CHANNEL
entity_column: ENTITY
period_columns:
- POSTING_MONTH
- POSTING_YEAR
- POSTING_PERIOD
pii_columns: []
synonyms: []
built_from:
- fact_fynapse_slr_journals
- fact_kpmg_general_journal_account_entries
- fact_ledger_journal_lines
- dim_main_accounts
known_issues: []
proposed_fields: []
reviewed: false
---

# vw_cash_reconciliation

Cash reconciliation between Fynapse SLR journals and the general ledger, by entity, month, cash account and ledger dimensions

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `ENTITY` | string |  |  | `ENTITY` |
| `POSTING_MONTH` | date |  |  | `POSTING_MONTH` |
| `POSTING_YEAR` | int |  |  | `POSTING_YEAR` |
| `POSTING_PERIOD` | int |  |  | `POSTING_PERIOD` |
| `MAIN_ACCOUNT` | string |  |  | `MAIN_ACCOUNT` |
| `BANK_ACCOUNT_NAME` | string |  |  | `BANK_ACCOUNT_NAME` |
| `CASH_CATEGORY` | string |  |  | `CASH_CATEGORY` |
| `LEDGER_ACCOUNT` | string |  |  | `LEDGER_ACCOUNT` |
| `COST_CENTER` | string |  |  | `COST_CENTER` |
| `PROFIT_CENTER` | string |  |  | `PROFIT_CENTER` |
| `BUSINESS_INDICATOR` | string |  |  | `BUSINESS_INDICATOR` |
| `CHANNEL` | string |  |  | `CHANNEL` |
| `SLR_BUSINESS_EVENTS` | string |  |  | `SLR_BUSINESS_EVENTS` |
| `GL_JOURNAL_CATEGORIES` | string |  |  | `GL_JOURNAL_CATEGORIES` |
| `SLR_AMOUNT` | decimal |  |  | `SLR_AMOUNT` |
| `GL_FYNAPSE_AMOUNT` | decimal |  |  | `GL_FYNAPSE_AMOUNT` |
| `GL_OTHER_AMOUNT` | decimal |  |  | `GL_OTHER_AMOUNT` |
| `GL_TOTAL_AMOUNT` | decimal |  |  | `GL_TOTAL_AMOUNT` |
| `SLR_VS_GL_VARIANCE` | decimal | SLR_AMOUNT less GL_FYNAPSE_AMOUNT (signed). Show by company. |  | `SLR_VS_GL_VARIANCE` |
| `SLR_LINE_COUNT` | long |  |  | `SLR_LINE_COUNT` |
| `GL_FYNAPSE_LINE_COUNT` | long |  |  | `GL_FYNAPSE_LINE_COUNT` |
| `GL_OTHER_LINE_COUNT` | long |  |  | `GL_OTHER_LINE_COUNT` |
| `RECON_STATUS` | string |  |  | `RECON_STATUS` |
