---
name: access_screen_dim_role
schema: silver
layer: silver
domain: controls
type: table
status: active
purpose: Access types (roles) available per application in the access review.
grain: one row per role_id (one role of one application)
primary_key:
- role_id
entity_column: null
period_columns: []
pii_columns: []
synonyms: []
built_from: []
known_issues: []
proposed_fields:
- grain
reviewed: false
---

# access_screen_dim_role

Access screen: access types (roles) per application.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `role_id` | long |  |  | `role_id` |
| `application_id` | int |  |  | `application_id` |
| `source_role_id` | string |  |  | `source_role_id` |
| `source_role_name` | string |  |  | `source_role_name` |
| `role_description` | string |  |  | `role_description` |
| `created_at` | timestamp |  |  | `created_at` |
