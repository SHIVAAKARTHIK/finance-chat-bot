---
name: fa_monthly_depreciation_trend
schema: gold
layer: gold
domain: fa
type: view
status: active
purpose: Monthly depreciation per company from the asset journal.
grain: one row per company and month
primary_key:
- TRANSACTION_YEAR_MONTH
entity_column: LEGAL_ENTITY
period_columns:
- TRANSACTION_YEAR_MONTH
pii_columns: []
synonyms:
- depreciation
- monthly depreciation
- depreciation trend
built_from:
- fact_asset_journal
- fact_asset_master_transactions
known_issues: []
proposed_fields: []
reviewed:
- grain
- purpose
- synonyms
---

# fa_monthly_depreciation_trend

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `TRANSACTION_TYPE` | string | Journal transaction type. |  | `TRANSACTION_TYPE` |
| `TRANSACTION_YEAR_MONTH` | string | Month as yyyy-MM text. |  | `TRANSACTION_YEAR_MONTH` |
| `DEPRECIATION` | decimal | Sum of journal credit amounts of type Depreciation. |  | `DEPRECIATION` |
| `LEGAL_ENTITY` | string | Company code. |  | `LEGAL_ENTITY` |

## Values

**TRANSACTION_TYPE**
- `Depreciation`

**DEPRECIATION**
- `23170.95`
- `22423.5`
- `29479.76`
- `20928.6`
- `18609.6`

## Notes

- Includes draft and unapproved journal lines, and excludes depreciation adjustments: say so.
