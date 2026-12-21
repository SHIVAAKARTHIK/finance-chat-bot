---
name: dim_coa
schema: gold
layer: gold
domain: gl
type: table
status: active
purpose: Chart of accounts with statutory/MGA basis and reporting hierarchy.
grain: one row per account and STAT/MGA basis
primary_key:
- Future State CoA
- STAT or MGA
entity_column: null
period_columns: []
pii_columns: []
synonyms: []
built_from: []
known_issues: []
proposed_fields: []
reviewed: false
---

# dim_coa

Created by the file upload UI

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `Future State CoA` | long |  |  | `Future State CoA` |
| `Future State CoA Name` | string |  |  | `Future State CoA Name` |
| `STAT or MGA` | string |  |  | `STAT or MGA` |
| `Type` | string |  |  | `Type` |
| `Level 0` | string |  |  | `Level 0` |
| `Level 1` | string |  |  | `Level 1` |
| `Level 2` | string |  |  | `Level 2` |
| `Level 3` | string |  |  | `Level 3` |
| `Level 4` | string |  |  | `Level 4` |
| `Level 5` | string |  |  | `Level 5` |
| `Level 6` | string |  |  | `Level 6` |
