---
name: fa_capitalized_value_trend
schema: gold
layer: gold
domain: fa
type: view
status: active
purpose: Acquisition price and date of assets that are open today, for a capitalized value trend.
grain: one row per open asset book
primary_key:
- FIXED_ASSET_NUMBER
entity_column: LEGAL_ENTITY
period_columns:
- ACQUISITION_DATE
pii_columns: []
synonyms:
- capitalized value
- capitalization trend
built_from:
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

# fa_capitalized_value_trend

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `FIXED_ASSET_NUMBER` | string | Asset number. |  | `FIXED_ASSET_NUMBER` |
| `LEGAL_ENTITY` | string | Company code. |  | `LEGAL_ENTITY` |
| `ACQUISITION_DATE` | date | Group by its month for a trend. |  | `ACQUISITION_DATE` |
| `STATUS` | string | Book status (always Open). |  | `STATUS` |
| `ACQUISITION_PRICE` | decimal | Acquisition price. |  | `ACQUISITION_PRICE` |

## Values

**ACQUISITION_DATE**
- `2026-01-01 00:00:00`
- `2026-10-01 00:00:00`
- `2026-10-23 00:00:00`

**STATUS**
- `Open`

## Notes

- Only open assets: sold and scrapped assets drop out, so earlier months are understated.
