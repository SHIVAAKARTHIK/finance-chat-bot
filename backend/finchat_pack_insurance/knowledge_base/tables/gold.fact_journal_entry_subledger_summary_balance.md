---
name: fact_journal_entry_subledger_summary_balance
schema: gold
layer: gold
domain: subledger
type: view
status: active
purpose: Monthly MTD/QTD/YTD/LTD balance summary of Fynapse subledger journal activity by account and finance dimensions.
grain: one row per account; entity; posting period and business dimension combination
primary_key:
- LEGAL_ENTITY_CODE
- ACCOUNT_NUMBER
- JL_POSTING_YEAR
- JL_POSTING_MONTH
- PROFIT_CENTER
- COST_CENTER
- BUSINESS_INDICATOR
- LOB
- BUSINESS_EVENT
entity_column: LEGAL_ENTITY_CODE
period_columns:
- JL_POSTING_YEAR
- JL_POSTING_MONTH
- JL_POSTING_QUARTER
pii_columns: []
synonyms: []
built_from:
- fact_fynapse_slr_journals
known_issues: []
proposed_fields: []
reviewed: false
---

# fact_journal_entry_subledger_summary_balance

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `LEGAL_ENTITY_CODE` | string |  |  | `LEGAL_ENTITY_CODE` |
| `ACCOUNT_NUMBER` | string |  |  | `ACCOUNT_NUMBER` |
| `PROFIT_CENTER` | string |  |  | `PROFIT_CENTER` |
| `INTERCOMPANY` | string |  |  | `INTERCOMPANY` |
| `BUSINESS_INDICATOR` | string |  |  | `BUSINESS_INDICATOR` |
| `ASLOB` | string |  |  | `ASLOB` |
| `POSTING_LAYER` | string |  |  | `POSTING_LAYER` |
| `BUSINESS_EVENT` | string |  |  | `BUSINESS_EVENT` |
| `CAT_CODE` | string |  |  | `CAT_CODE` |
| `STATE` | string |  |  | `STATE` |
| `TREATY_BUSINESS_TYPE` | string |  |  | `TREATY_BUSINESS_TYPE` |
| `COST_CENTER` | string |  |  | `COST_CENTER` |
| `PARENT_ENTITY` | string |  |  | `PARENT_ENTITY` |
| `LOB` | string |  |  | `LOB` |
| `REINSURER_ID` | string |  |  | `REINSURER_ID` |
| `ACCIDENT_YEAR` | string |  |  | `ACCIDENT_YEAR` |
| `TAX_YEAR` | string |  |  | `TAX_YEAR` |
| `CATEGORIES` | string |  |  | `CATEGORIES` |
| `SUBLINE_TYPE` | string |  |  | `SUBLINE_TYPE` |
| `SOURCE_SYSTEM` | string |  |  | `SOURCE_SYSTEM` |
| `SOURCE_TYPE` | string |  |  | `SOURCE_TYPE` |
| `JL_POSTING_MONTH` | int |  |  | `JL_POSTING_MONTH` |
| `JL_POSTING_YEAR` | int |  |  | `JL_POSTING_YEAR` |
| `JL_POSTING_QUARTER` | decimal |  |  | `JL_POSTING_QUARTER` |
| `MTD_AMOUNT` | decimal | Movement of the posting month, transaction amounts. |  | `MTD_AMOUNT` |
| `QTD_AMOUNT` | decimal | Running total within the quarter: take one posting month. |  | `QTD_AMOUNT` |
| `YTD_AMOUNT` | decimal | Running total within the year: take one posting month. |  | `YTD_AMOUNT` |
| `LTD_AMOUNT` | decimal | Running total of all months: take one posting month. |  | `LTD_AMOUNT` |

## Notes

- Posting month, quarter and year come from the journal CORE_DATE.
- 'NVS' in a dimension means no value.
- No currency column: if the journals hold more than one transaction currency, use the journals.
