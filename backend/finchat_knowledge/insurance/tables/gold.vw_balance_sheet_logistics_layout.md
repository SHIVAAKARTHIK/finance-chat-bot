---
name: vw_balance_sheet_logistics_layout
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: Row layout (headers; detail lines; subtotals; Total Assets; Total Liabilities & Equity; balance check) for the logistics
  balance sheet. Join BS_LINE to vw_balance_sheet_logistics.BS_LINE.
grain: one row per balance-sheet display line
primary_key:
- LINE_SORT
entity_column: null
period_columns: []
pii_columns: []
synonyms: []
built_from: []
known_issues: []
proposed_fields: []
reviewed: false
---

# vw_balance_sheet_logistics_layout

Row layout (headers, detail lines, subtotals, Total Assets, Total Liabilities & Equity, balance check) for the logistics balance sheet. Join BS_LINE to vw_balance_sheet_logistics.BS_LINE.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `LINE_SORT` | int |  |  | `LINE_SORT` |
| `LINE_NAME` | string |  |  | `LINE_NAME` |
| `BS_LINE` | string |  |  | `BS_LINE` |
| `LINE_TYPE` | string |  |  | `LINE_TYPE` |
| `SECTION` | string |  |  | `SECTION` |
| `SECTION_SORT` | int |  |  | `SECTION_SORT` |
| `INDENT` | int |  |  | `INDENT` |
| `IS_BOLD` | boolean |  |  | `IS_BOLD` |
| `VARIANCE_SIGN` | int |  |  | `VARIANCE_SIGN` |
| `LINE_DISPLAY` | string |  |  | `LINE_DISPLAY` |
| `ROW_BG_COLOR` | string |  |  | `ROW_BG_COLOR` |
| `ROW_FONT_COLOR` | string |  |  | `ROW_FONT_COLOR` |
