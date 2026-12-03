---
name: manage_bus_kpi
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: Displays MTD; QTD and YTD business KPIs for each legal entity.
grain: one row per KPI and legal entity
primary_key:
- SECTION
- KPI
- LEGAL_ENTITY
- POSTING_SCHEMA
entity_column: LEGAL_ENTITY
period_columns: []
pii_columns: []
synonyms:
- total revenue
- headline revenue
- business summary
built_from: []
known_issues: []
proposed_fields: []
reviewed:
- totals_need
totals_need:
- KPI
- POSTING_SCHEMA
---

# manage_bus_kpi

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `SECTION` | string |  |  | `SECTION` |
| `KPI` | string | Which figure the row holds. |  | `KPI` |
| `MTD_AMOUNT` | string |  |  | `MTD_AMOUNT` |
| `QTD_AMOUNT` | string |  |  | `QTD_AMOUNT` |
| `YTD_AMOUNT` | string | Year to date amount, stored as text. |  | `YTD_AMOUNT` |
| `LEGAL_ENTITY` | string |  |  | `LEGAL_ENTITY` |
| `POSTING_SCHEMA` | string | Accounting standard of the figure. |  | `POSTING_SCHEMA` |

## Values

**SECTION**
- `Reports and Insights Overview`

**KPI**
- `Revenue`
- `Cash Position`
- `Net Income`
- `EBITDA`
- `Working Capital`
- `Operating Expense`
- `Gross Margin`
- `Operating Margin`

**POSTING_SCHEMA**
- `US_GAAP`
- `US_STAT`
