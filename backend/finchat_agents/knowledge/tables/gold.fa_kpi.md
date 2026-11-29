---
name: fa_kpi
schema: gold
layer: gold
domain: fa
type: view
status: active
purpose: 'Fixed-asset summary tiles per company: lifecycle totals and capitalization, depreciation and disposal workflow amounts
  and counts.'
grain: one row per section and KPI
primary_key:
- SECTION
- KPI
entity_column: LEGAL_ENTITY
period_columns: []
pii_columns: []
synonyms:
- fixed asset summary
- capitalization workflow
- depreciation workflow
built_from: []
known_issues: []
proposed_fields: []
reviewed:
- purpose
- synonyms
---

# fa_kpi

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `SECTION` | string | Tile group. |  | `SECTION` |
| `KPI` | string | Tile name. |  | `KPI` |
| `AMOUNT` | double | Tile amount. |  | `AMOUNT` |
| `COUNT` | long | Number of books or journal lines, depending on the tile. |  | `COUNT` |
| `LEGAL_ENTITY` | string | Company code. |  | `LEGAL_ENTITY` |
| `POSTING_SCHEMA` | string |  |  | `POSTING_SCHEMA` |

## Values

**SECTION**
- `Asset Lifecycle`
- `Capitalization workflow`
- `In service`

**KPI**
- `Capitalized`
- `Draft`
- `Depreciation: Exceptions`
- `Disposal pending`
- `Review`
- `In service`
- `Depreciation: Calculated`
- `Depreciation: Pending Approval`
- `Approval`
- `Retired`
- `Depreciation: Posted`

**AMOUNT**
- `2166600`
- `1848641.72`
- `2035900`
- `14217.86`
- `18900`
- `1000`
- `-314.03`
- `-303.8`
- `100`
- `-31900`
- `-298.84`
- `-228803.04`

**COUNT**
- `1`
- `9`
- `189`
- `199`
- `1763`

**POSTING_SCHEMA**
- `GAAP`

## Notes

- Workflow counts are journal lines, not assets.
- The "In service" amount is calculated across all companies and repeated on each: do not report it by company.
- The disposal stages filter other transaction type names than the asset journal uses: use disposal_workbench.
- Rows are different measures: do not add across KPI names.
