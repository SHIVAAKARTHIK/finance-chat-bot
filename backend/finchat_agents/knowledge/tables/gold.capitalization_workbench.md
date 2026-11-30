---
name: capitalization_workbench
schema: gold
layer: gold
domain: fa
type: view
status: active
purpose: Assets waiting to be capitalized (books not yet acquired), with their journal lines.
grain: one row per ASSET_ID (one asset awaiting capitalization)
primary_key:
- ASSET_ID
entity_column: LEGAL_ENTITY
period_columns:
- CAPITALIZATION_DATE
pii_columns: []
synonyms:
- ready to capitalize
- capitalization pipeline
built_from:
- dim_fixed_assets
- dim_fixed_asset_books
- fact_asset_journal
- fact_asset_master_transactions
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed:
- no_sum_columns
- purpose
- synonyms
no_sum_columns:
- AMOUNT
---

# capitalization_workbench

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `JOURNAL_ID` | string |  |  | `JOURNAL_ID` |
| `ASSET_ID` | string |  |  | `ASSET_ID` |
| `ASSET_DESCRIPTION` | string |  |  | `ASSET_DESCRIPTION` |
| `AMOUNT` | decimal | Acquisition price, repeated on every journal line of the asset. |  | `AMOUNT` |
| `STATUS` | string | Always 'Ready to Capitalize'. |  | `STATUS` |
| `CAPITALIZATION_DATE` | date |  |  | `CAPITALIZATION_DATE` |
| `LEGAL_ENTITY` | string |  |  | `LEGAL_ENTITY` |

## Values

**JOURNAL_ID**
- `None`
- `100-000135`
- `100-000131`
- `100-000224`
- `100-000214`

**AMOUNT**
- `0`

**STATUS**
- `Ready to Capitalize`

**CAPITALIZATION_DATE**
- `2026-10-16 00:00:00`

## Notes

- Count distinct company and asset, and take each amount once.
- Not checked for mixing companies: for counts by company use dim_fixed_asset_books with STATUS 'NoAcquisition'.
- Other capitalization stages are not in this view: use fa_kpi or fact_asset_journal.
