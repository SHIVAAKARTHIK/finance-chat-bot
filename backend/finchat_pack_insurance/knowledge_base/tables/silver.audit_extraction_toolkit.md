---
name: audit_extraction_toolkit
schema: silver
layer: silver
domain: audit
type: table
status: active
purpose: List of audit data extracts with source system; format and download link.
grain: one row per HASH_KEY (one extract option)
primary_key:
- HASH_KEY
entity_column: null
period_columns: []
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from: []
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed: false
---

# audit_extraction_toolkit

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `Extract` | string |  |  | `Extract` |
| `Source_system` | string |  |  | `Source_system` |
| `Format` | string |  |  | `Format` |
| `Action` | string |  |  | `Action` |
| `source_file_name` | string |  |  | `source_file_name` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
