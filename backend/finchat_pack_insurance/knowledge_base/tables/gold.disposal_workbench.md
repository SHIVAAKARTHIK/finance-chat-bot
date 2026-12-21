---
name: disposal_workbench
schema: gold
layer: gold
domain: fa
type: view
status: active
purpose: Disposal workbench view. Not used for answers.
grain: one row per ASSET_ID (one asset disposal)
primary_key:
- ASSET_ID
entity_column: LEGAL_ENTITY
period_columns:
- REQUEST_DATE
pii_columns: []
synonyms:
- disposals
- disposed assets
- retirements
- asset sales
- scrapped assets
built_from:
- dim_fixed_assets
- dim_fixed_asset_books
- fact_asset_journal
- fact_asset_master_transactions
known_issues:
- code: unreliable
  note: it mixes disposals between companies that share asset numbers.
proposed_fields:
- grain
- primary_key
reviewed:
- known_issues
- purpose
- superseded_by
- synonyms
superseded_by:
- silver.fact_asset_journal
---

# disposal_workbench

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `ASSET_ID` | string |  |  | `ASSET_ID` |
| `CATEGORY` | string |  |  | `CATEGORY` |
| `ASSET_DESCRIPTION` | string |  |  | `ASSET_DESCRIPTION` |
| `DISPOSAL_TYPE` | string | Sale or scrap. |  | `DISPOSAL_TYPE` |
| `BOOK_VALUE` | decimal | Indicative: can be overstated with several journal lines. |  | `BOOK_VALUE` |
| `SALE_VALUE` | decimal | Journal credit plus debit; empty if either is empty. |  | `SALE_VALUE` |
| `GAIN_LOSS` | decimal | Indicative: can be overstated with several journal lines. |  | `GAIN_LOSS` |
| `REQUEST_DATE` | date | Journal transaction date. |  | `REQUEST_DATE` |
| `STATUS` | string | Scheduled, Pending Approval, Not Posted or Completed. |  | `STATUS` |
| `LEGAL_ENTITY` | string |  |  | `LEGAL_ENTITY` |
| `JOURNAL_ID` | string |  |  | `JOURNAL_ID` |

## Notes

- Not used: take disposals from fact_asset_journal, gain or loss from fact_asset_master_transactions.
- Remove the flag only after the view joins on company and its rows match the journal.
