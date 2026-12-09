---
name: vw_income_statement_layout
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: 'Income statement presentation layout: ordered rows (headers, detail lines, subtotals, spacers, net income) for the
  Power BI P&L matrix, with indented display labels and row colours. Join IS_LINE to vw_income_statement.IS_LINE.'
grain: one row per income-statement display line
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

# vw_income_statement_layout

Income statement presentation layout: ordered rows (headers, detail lines, subtotals, spacers, net income) for the Power BI P&L matrix, with indented display labels and row colours. Join IS_LINE to vw_income_statement.IS_LINE.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `LINE_SORT` | int |  |  | `LINE_SORT` |
| `LINE_NAME` | string |  |  | `LINE_NAME` |
| `IS_LINE` | string |  |  | `IS_LINE` |
| `LINE_TYPE` | string |  |  | `LINE_TYPE` |
| `SECTION` | string |  |  | `SECTION` |
| `SECTION_SORT` | int |  |  | `SECTION_SORT` |
| `INDENT` | int |  |  | `INDENT` |
| `IS_BOLD` | boolean |  |  | `IS_BOLD` |
| `VARIANCE_SIGN` | int |  |  | `VARIANCE_SIGN` |
| `LINE_DISPLAY` | string |  |  | `LINE_DISPLAY` |
| `ROW_BG_COLOR` | string |  |  | `ROW_BG_COLOR` |
| `ROW_FONT_COLOR` | string |  |  | `ROW_FONT_COLOR` |
