---
name: vw_slr_gl_reconciliation
schema: gold
layer: gold
domain: subledger
type: view
status: active
purpose: SLR (Fynapse) vs GL (D365) reconciliation by entity, main account and accounting date
grain: one row per entity; account and accounting date
primary_key:
- slr_entity
- slr_account
- accounting_date
entity_column: slr_entity
period_columns:
- accounting_date
- posting_year
- posting_month
- posting_period
pii_columns: []
synonyms: []
built_from:
- fact_fynapse_slr_journals
- fact_kpmg_general_journal_account_entries
known_issues: []
proposed_fields: []
reviewed: false
---

# vw_slr_gl_reconciliation

SLR (Fynapse) vs GL (D365) reconciliation by entity, main account and accounting date

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `slr_entity` | string |  |  | `slr_entity` |
| `slr_account` | string |  |  | `slr_account` |
| `accounting_date` | date |  |  | `accounting_date` |
| `posting_year` | int |  |  | `posting_year` |
| `posting_month_no` | int |  |  | `posting_month_no` |
| `posting_month` | string |  |  | `posting_month` |
| `posting_period` | string |  |  | `posting_period` |
| `mdp_slr_amount` | decimal | Subledger amount of the account and date (signed). |  | `mdp_slr_amount` |
| `d365_amount` | decimal | Ledger amount of the account and date (signed). |  | `d365_amount` |
| `slr_gl_difference` | decimal | Difference between the two (signed): total it as absolute values. |  | `slr_gl_difference` |
| `slr_line_count` | long |  |  | `slr_line_count` |
| `gl_line_count` | long |  |  | `gl_line_count` |
| `matching_status` | string |  |  | `matching_status` |
| `last_refreshed` | timestamp |  |  | `last_refreshed` |

## Notes

- Signed amounts of debits and credits cancel in totals: a zero total does not mean the amounts are empty. Use
  SUM(ABS()) per company.
- Company codes can differ in case from other tables: compare with upper(trim()).
