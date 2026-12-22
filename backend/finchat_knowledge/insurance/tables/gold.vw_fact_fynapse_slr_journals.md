---
name: vw_fact_fynapse_slr_journals
schema: gold
layer: gold
domain: subledger
type: view
status: active
purpose: Fynapse subledger journal lines, a direct copy of silver fact_fynapse_slr_journals with the same rows and columns.
grain: one row per JOURNAL_LINE_ID (one Fynapse journal line)
primary_key:
- JOURNAL_LINE_ID
entity_column: PARENT_ENTITY
period_columns:
- CORE_DATE
- TRANSACTION_DATE
- FISCAL_YEAR
- PERIOD
pii_columns: []
synonyms: []
built_from:
- fact_fynapse_slr_journals
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed:
- purpose
---

# vw_fact_fynapse_slr_journals

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `JOURNAL_ID` | string |  |  | `JOURNAL_ID` |
| `ORIGIN_JOURNAL_ID` | string |  |  | `ORIGIN_JOURNAL_ID` |
| `CORE_DATE` | date |  |  | `CORE_DATE` |
| `JOURNAL_TYPE` | string |  |  | `JOURNAL_TYPE` |
| `ACCOUNTING_CONFIG` | string |  |  | `ACCOUNTING_CONFIG` |
| `ACCOUNT` | string |  |  | `ACCOUNT` |
| `TRANSACTION_AMOUNT` | decimal |  |  | `TRANSACTION_AMOUNT` |
| `TRANSACTION_CURRENCY` | string |  |  | `TRANSACTION_CURRENCY` |
| `JOURNAL_LINE_ID` | string |  |  | `JOURNAL_LINE_ID` |
| `JOURNAL_LINE_NO` | int |  |  | `JOURNAL_LINE_NO` |
| `ORIGIN_JOURNAL_LINE_ID` | string |  |  | `ORIGIN_JOURNAL_LINE_ID` |
| `REVERSES` | string |  |  | `REVERSES` |
| `REVERSED_BY` | string |  |  | `REVERSED_BY` |
| `INGESTION_ID` | string |  |  | `INGESTION_ID` |
| `FISCAL_YEAR` | int |  |  | `FISCAL_YEAR` |
| `PERIOD` | int |  |  | `PERIOD` |
| `FUNCTIONAL_AMOUNT` | decimal |  |  | `FUNCTIONAL_AMOUNT` |
| `FUNCTIONAL_CURRENCY` | string |  |  | `FUNCTIONAL_CURRENCY` |
| `PARENT_ENTITY` | string |  |  | `PARENT_ENTITY` |
| `CHILD_ENTITY` | string |  |  | `CHILD_ENTITY` |
| `BUSINESS_EVENT` | string |  |  | `BUSINESS_EVENT` |
| `COST_CENTER` | string |  |  | `COST_CENTER` |
| `PROFIT_CENTER` | string |  |  | `PROFIT_CENTER` |
| `ASLOB` | string |  |  | `ASLOB` |
| `LOB` | string |  |  | `LOB` |
| `STATE` | string |  |  | `STATE` |
| `TREATY_BUSINESS_TYPE` | string |  |  | `TREATY_BUSINESS_TYPE` |
| `REINSURER_ID` | string |  |  | `REINSURER_ID` |
| `TREATY_ID` | string |  |  | `TREATY_ID` |
| `ACCIDENT_YEAR` | int |  |  | `ACCIDENT_YEAR` |
| `TAX_YEAR` | int |  |  | `TAX_YEAR` |
| `COVERAGE_NUMBER` | string |  |  | `COVERAGE_NUMBER` |
| `POLICY_VERSION` | string |  |  | `POLICY_VERSION` |
| `CAT_CODE` | string |  |  | `CAT_CODE` |
| `INVOICE_NUMBER` | string |  |  | `INVOICE_NUMBER` |
| `CHECK_NUMBER` | string |  |  | `CHECK_NUMBER` |
| `CARRIER_CODE` | string |  |  | `CARRIER_CODE` |
| `INTERCOMPANY` | string |  |  | `INTERCOMPANY` |
| `SUBLINE_CODE` | string |  |  | `SUBLINE_CODE` |
| `SUBLINE_TYPE` | string |  |  | `SUBLINE_TYPE` |
| `SOURCE_SYSTEM` | string |  |  | `SOURCE_SYSTEM` |
| `BUSINESS_INDICATOR` | string |  |  | `BUSINESS_INDICATOR` |
| `CLAIM_NUMBER` | string |  |  | `CLAIM_NUMBER` |
| `REINSURANCE_LAYER` | string |  |  | `REINSURANCE_LAYER` |
| `LOSS_TYPE` | string |  |  | `LOSS_TYPE` |
| `CAUSE_OF_LOSS` | string |  |  | `CAUSE_OF_LOSS` |
| `EXPENSE_TYPE` | string |  |  | `EXPENSE_TYPE` |
| `CATEGORIES` | string |  |  | `CATEGORIES` |
| `SOURCE_TRANSACTION_ID` | string |  |  | `SOURCE_TRANSACTION_ID` |
| `JOURNAL_LINE_DEF` | string |  |  | `JOURNAL_LINE_DEF` |
| `REPORTING_CURRENCY` | string |  |  | `REPORTING_CURRENCY` |
| `REPORTING_AMOUNT` | decimal |  |  | `REPORTING_AMOUNT` |
| `TXT1` | string |  |  | `TXT1` |
| `TXT2` | string |  |  | `TXT2` |
| `TXT3` | string |  |  | `TXT3` |
| `TXT4` | string |  |  | `TXT4` |
| `TXT5` | string |  |  | `TXT5` |
| `AMT1` | decimal |  |  | `AMT1` |
| `AMT2` | decimal |  |  | `AMT2` |
| `AMT3` | decimal |  |  | `AMT3` |
| `DATE1` | date |  |  | `DATE1` |
| `DATE2` | date |  |  | `DATE2` |
| `DATE3` | date |  |  | `DATE3` |
| `TXT6` | string |  |  | `TXT6` |
| `TXT7` | string |  |  | `TXT7` |
| `TXT8` | string |  |  | `TXT8` |
| `TXT9` | string |  |  | `TXT9` |
| `TXT10` | string |  |  | `TXT10` |
| `AMT4` | decimal |  |  | `AMT4` |
| `AMT5` | decimal |  |  | `AMT5` |
| `AMT6` | decimal |  |  | `AMT6` |
| `DATE4` | date |  |  | `DATE4` |
| `DATE5` | date |  |  | `DATE5` |
| `DATE6` | date |  |  | `DATE6` |
| `TRANSACTION_DATE` | date |  |  | `TRANSACTION_DATE` |

## Empty columns

Empty in every row: `ORIGIN_JOURNAL_LINE_ID`, `REVERSES`, `REVERSED_BY`, `FISCAL_YEAR`, `PERIOD`, `TREATY_BUSINESS_TYPE`, `REINSURER_ID`, `TREATY_ID`, `COVERAGE_NUMBER`, `INVOICE_NUMBER`, `CHECK_NUMBER`, `REINSURANCE_LAYER`, `CATEGORIES`, `JOURNAL_LINE_DEF`, `TXT2`, `TXT3`, `TXT4`, `TXT5`, `DATE1`, `DATE2`, `DATE3`, `TXT6`, `TXT7`, `TXT8`, `TXT9`, `TXT10`, `DATE4`, `DATE5`, `DATE6`. Do not filter or group on them.
