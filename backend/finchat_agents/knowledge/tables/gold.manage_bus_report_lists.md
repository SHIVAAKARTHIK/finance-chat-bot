---
name: manage_bus_report_lists
schema: gold
layer: gold
domain: null
type: table
status: active
purpose: Catalog of management; control and financial reports with owners and links.
grain: one row per report
primary_key:
- REPORT
entity_column: LEGAL_ENTITY
period_columns: []
pii_columns:
- OWNER
synonyms: []
built_from: []
known_issues: []
proposed_fields: []
reviewed: false
---

# manage_bus_report_lists

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `REPORT` | string |  |  | `REPORT` |
| `LIBRARY` | string |  |  | `LIBRARY` |
| `OWNER` | string |  |  | `OWNER` |
| `FREQUENCY` | string |  |  | `FREQUENCY` |
| `LINK` | string |  |  | `LINK` |
| `REPORTING_TYPE` | string |  |  | `REPORTING_TYPE` |
| `LEGAL_ENTITY` | long |  |  | `LEGAL_ENTITY` |
