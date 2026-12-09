---
name: fa_asset_register
schema: gold
layer: gold
domain: fa
type: view
status: active
purpose: 'Fixed-asset register of open assets for some companies only: cost, net book value (book value), accumulated
  depreciation, category, location and company. Use for one company it holds; for all companies use the silver asset books
  and transactions.'
grain: one row per open fixed asset and company (a second row appears if an asset's grouped details differ)
primary_key:
- LEGAL_ENTITY
- ASSET_ID
entity_column: LEGAL_ENTITY
period_columns:
- CAPITALIZATION_DATE
- DEPRECIATION_LAST_RUN
pii_columns: []
synonyms:
- book value
- net book value
- NBV
- asset register
- asset count
- asset cost
- accumulated depreciation
built_from:
- dim_fixed_assets
- dim_fixed_asset_books
- fact_asset_master_transactions
known_issues: []
proposed_fields:
- primary_key
reviewed:
- grain
- purpose
- synonyms
---

# fa_asset_register

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `ASSET_ID` | string | Asset number. |  | `ASSET_ID` |
| `DESCRIPTION` | string | Asset description. |  | `DESCRIPTION` |
| `CATEGORY` | string | Asset class (fixed asset group). |  | `CATEGORY` |
| `COST` | decimal | Acquisition cost from the asset book. |  | `COST` |
| `NBV` | decimal | Net book value: all asset transaction amounts added up. |  | `NBV` |
| `AGE_DAYS` | int | Days from acquisition to today. |  | `AGE_DAYS` |
| `LOCATION` | string | Asset location. |  | `LOCATION` |
| `DEPRECIATION_LAST_RUN` | string | Last depreciation run (text: cast to date). |  | `DEPRECIATION_LAST_RUN` |
| `CAPITALIZATION_DATE` | string | Capitalization date (text: cast to date). |  | `CAPITALIZATION_DATE` |
| `CUMULATIVE_DEPRECIATION` | decimal | Accumulated depreciation, stored negative. |  | `CUMULATIVE_DEPRECIATION` |
| `LEGAL_ENTITY` | string | Company code. |  | `LEGAL_ENTITY` |
| `USEFUL_LIFE` | string | Service life in years (text). | useful life | `USEFUL_LIFE` |
| `REMAINING_LIFE` | string | Depreciation periods remaining, not years (text): compare with USEFUL_LIFE before converting. | remaining useful life | `REMAINING_LIFE` |

## Notes

- Holds only assets whose book status is Open, and only some companies: assets of other companies are missing. For
  all companies, or a company with no rows here, use silver dim_fixed_asset_books and fact_asset_master_transactions.
- NBV and accumulated depreciation are already totalled per asset: do not join transactions to this view and add them again.
