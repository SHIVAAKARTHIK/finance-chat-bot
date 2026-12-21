---
name: fact_fynapse_slr_journals
schema: silver
layer: silver
domain: subledger
type: fact
status: active
purpose: 'Fynapse subledger journal lines: one row per journal line with parent entity, fiscal year and period, source system,
  journal type, business event, account and amounts in transaction, functional and reporting currency.'
grain: one row per journal line (JOURNAL_LINE_ID)
primary_key:
- JOURNAL_LINE_ID
entity_column: PARENT_ENTITY
period_columns:
- FISCAL_YEAR
- PERIOD
- CORE_DATE
pii_columns: []
synonyms:
- fynapse
- subledger
- sub ledger
- slr
- journal lines
- journal line
- journals
- slr journals
- source system
- business event
known_issues:
- code: entity_values_changing
  note: PARENT_ENTITY values were recently changed by the data team (being confirmed). Never assume entity values; check current
    values with get_column_values on PARENT_ENTITY before filtering, and say so if a requested entity is not present.
- code: empty_column
  note: Some columns, such as REVERSES, may be empty; check before using them and say so instead of inventing values.
- code: empty_column
  note: FISCAL_YEAR and PERIOD may be empty. Use CORE_DATE for period or month questions and check these columns
    before filtering on them.
reviewed: true
proposed_fields: []
---

# fact_fynapse_slr_journals

Fynapse subledger journal lines: one row per journal line with parent entity, fiscal year and period, source system,
journal type, business event, account and amounts in transaction, functional and reporting currency.

> Columns have real types here (numbers are numbers, CORE_DATE is a date); no casting needed.
> Entity = PARENT_ENTITY. Check its current values with `get_column_values`; they changed recently.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `JOURNAL_LINE_ID` | string | Unique journal line id (grain). | journal line | `JOURNAL_LINE_ID` |
| `JOURNAL_ID` | string | Journal id; a journal has several lines. "How many journals" = COUNT(DISTINCT JOURNAL_ID). | journal, journals, journal id | `JOURNAL_ID` |
| `JOURNAL_LINE_NO` | integer | Line number within the journal. | line number | `JOURNAL_LINE_NO` |
| `PARENT_ENTITY` | string | Legal entity code. This is THE entity column. | entity, legal entity, parent entity, company | `PARENT_ENTITY` |
| `CONTRA_FLAG` | string | Contra lines are automatic mirror lines posted to a clearing account; leave them out of business totals. |  | `CONTRA_FLAG` |
| `CHILD_ENTITY` | string | Business segment within the entity. Not the legal entity. | child entity, sub entity, sub-unit | `CHILD_ENTITY` |
| `FISCAL_YEAR` | integer | Fiscal year, e.g. 2026. | fiscal year, year | `FISCAL_YEAR` |
| `PERIOD` | integer | Fiscal period number within FISCAL_YEAR (map a month via CORE_DATE). | fiscal period, period | `PERIOD` |
| `CORE_DATE` | date | Period month-end date; use it to map a month name to FISCAL_YEAR + PERIOD. | date, posting date, month | `CORE_DATE` |
| `SOURCE_SYSTEM` | string | Upstream source system. | source system, source, integration | `SOURCE_SYSTEM` |
| `JOURNAL_TYPE` | string | Journal type. | journal type | `JOURNAL_TYPE` |
| `ACCOUNT` | string | GL account. | account, gl account | `ACCOUNT` |
| `BUSINESS_EVENT` | string | Business event that created the line. | business event, event | `BUSINESS_EVENT` |
| `LOB` | string | Line of business. | line of business, lob | `LOB` |
| `COST_CENTER` | string | Cost center. | cost center, cost centre | `COST_CENTER` |
| `REVERSES` | string | Populated when this line reverses another line. | reversal, reversals, reverses | `REVERSES` |
| `TRANSACTION_CURRENCY` | string | Transaction currency. | transaction currency, currency | `TRANSACTION_CURRENCY` |
| `TRANSACTION_AMOUNT` | decimal | Amount in transaction currency. | transaction amount | `TRANSACTION_AMOUNT` |
| `FUNCTIONAL_CURRENCY` | string | Functional currency of the entity. | functional currency | `FUNCTIONAL_CURRENCY` |
| `FUNCTIONAL_AMOUNT` | decimal | Amount in functional currency. | functional amount | `FUNCTIONAL_AMOUNT` |
| `REPORTING_CURRENCY` | string | Reporting currency. | reporting currency | `REPORTING_CURRENCY` |
| `REPORTING_AMOUNT` | decimal | Amount in reporting currency (signed). "Net" = SUM; "gross" = SUM(ABS()). | reporting amount, amount, net amount, net, gross amount | `REPORTING_AMOUNT` |
| `ORIGIN_JOURNAL_ID` | string |  |  | `ORIGIN_JOURNAL_ID` |
| `ACCOUNTING_CONFIG` | string |  |  | `ACCOUNTING_CONFIG` |
| `ORIGIN_JOURNAL_LINE_ID` | string |  |  | `ORIGIN_JOURNAL_LINE_ID` |
| `REVERSED_BY` | string |  |  | `REVERSED_BY` |
| `INGESTION_ID` | string |  |  | `INGESTION_ID` |
| `PROFIT_CENTER` | string |  |  | `PROFIT_CENTER` |
| `ASLOB` | string |  |  | `ASLOB` |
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
| `BUSINESS_INDICATOR` | string |  |  | `BUSINESS_INDICATOR` |
| `CLAIM_NUMBER` | string |  |  | `CLAIM_NUMBER` |
| `REINSURANCE_LAYER` | string |  |  | `REINSURANCE_LAYER` |
| `LOSS_TYPE` | string |  |  | `LOSS_TYPE` |
| `CAUSE_OF_LOSS` | string |  |  | `CAUSE_OF_LOSS` |
| `EXPENSE_TYPE` | string |  |  | `EXPENSE_TYPE` |
| `CATEGORIES` | string |  |  | `CATEGORIES` |
| `SOURCE_TRANSACTION_ID` | string |  |  | `SOURCE_TRANSACTION_ID` |
| `JOURNAL_LINE_DEF` | string |  |  | `JOURNAL_LINE_DEF` |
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

## Named metrics

| Metric | Meaning | SQL | Additivity |
|---|---|---|---|
| `journal_line_count` | Number of journal lines. | `COUNT(*)` | additive |
| `journal_count` | Number of distinct journals. | `COUNT(DISTINCT JOURNAL_ID)` | non additive |
| `net_reporting_amount` | Net amount in reporting currency; a balanced subledger nets to about zero. | `SUM(REPORTING_AMOUNT)` | additive |
| `gross_reporting_amount` | Gross amount in reporting currency. | `SUM(ABS(REPORTING_AMOUNT))` | additive |

## Notes

- Period: FISCAL_YEAR and PERIOD may be empty, so do not filter on them without checking. Filter on CORE_DATE
  (for a month: `CORE_DATE >= DATE '2026-09-01' AND CORE_DATE < DATE '2026-10-01'`) and say that the fiscal period columns
  are empty when they are. Once they are filled, `SELECT DISTINCT FISCAL_YEAR, PERIOD, CORE_DATE` shows the mapping; never guess a period number.
- Revenue, P&L and trial-balance questions are not answerable from this subledger; say so instead of substituting
  journal amounts.
- Share of total only for counts or non-negative amounts.
- Debit = positive amount, credit = negative; signed totals cancel.
- No posted status is stored.
- No approved joins to other tables yet.
