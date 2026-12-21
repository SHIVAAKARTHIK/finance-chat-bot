---
name: vw_ultimates_analysis
schema: gold
layer: gold
domain: subledger
type: view
status: active
purpose: Ultimates analysis (Incurred Loss/LAE, IBNR Loss/LAE, Ultimates) on LTD balances from silver.fact_fynapse_slr_journals;
  posting month derived from TRANSACTION_DATE
grain: one row per company; loss dimensions and posting period
primary_key:
- Company
- LOB
- CAT_Code
- Business_Indicator
- Accident_Year
- Posting_Year
- Posting_Month
entity_column: Legal_Entity
period_columns:
- Posting_Year
- Posting_Month
pii_columns: []
synonyms: []
built_from:
- fact_fynapse_slr_journals
known_issues: []
proposed_fields: []
reviewed: false
---

# vw_ultimates_analysis

Ultimates analysis (Incurred Loss/LAE, IBNR Loss/LAE, Ultimates) on LTD balances from silver.fact_fynapse_slr_journals; posting month derived from TRANSACTION_DATE

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `Company` | string |  |  | `Company` |
| `LOB` | string |  |  | `LOB` |
| `CAT_Code` | string |  |  | `CAT_Code` |
| `Business_Indicator` | string |  |  | `Business_Indicator` |
| `Accident_Year` | int |  |  | `Accident_Year` |
| `Posting_Year` | int |  |  | `Posting_Year` |
| `Posting_Month` | int |  |  | `Posting_Month` |
| `Legal_Entity` | string |  |  | `Legal_Entity` |
| `ASLOB` | string |  |  | `ASLOB` |
| `Treaty_Business_Type` | string |  |  | `Treaty_Business_Type` |
| `Incurred_Loss` | decimal |  |  | `Incurred_Loss` |
| `Incurred_LAE` | decimal |  |  | `Incurred_LAE` |
| `IBNR_Loss` | decimal |  |  | `IBNR_Loss` |
| `IBNR_LAE` | decimal |  |  | `IBNR_LAE` |
| `Ultimates` | decimal |  |  | `Ultimates` |

## Empty columns

Empty in every row: `Treaty_Business_Type`. Do not filter or group on them.

## Notes

- Amounts are life to date balances: take one posting month and never add months together.
