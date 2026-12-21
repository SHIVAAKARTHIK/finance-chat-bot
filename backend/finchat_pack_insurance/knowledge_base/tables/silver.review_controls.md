---
name: review_controls
schema: silver
layer: silver
domain: controls
type: table
status: active
purpose: List of review controls (reference; requirement; owner; report link).
grain: one row per HASH_KEY (one control)
primary_key:
- HASH_KEY
entity_column: null
period_columns: []
pii_columns:
- Owner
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

# review_controls

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `Ref` | string |  |  | `Ref` |
| `Requirement` | string |  |  | `Requirement` |
| `Owner` | string |  |  | `Owner` |
| `Action` | string |  |  | `Action` |
| `source_file_name` | string |  |  | `source_file_name` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
