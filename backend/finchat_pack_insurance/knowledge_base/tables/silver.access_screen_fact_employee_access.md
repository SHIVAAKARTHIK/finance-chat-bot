---
name: access_screen_fact_employee_access
schema: silver
layer: silver
domain: controls
type: table
status: active
purpose: Shows which access type each employee holds on which legal entity.
grain: one row per access_id (one employee-role-entity access grant)
primary_key:
- access_id
entity_column: legal_entity_id
period_columns:
- effective_from
- effective_to
pii_columns:
- employee_email
synonyms: []
built_from: []
known_issues:
- code: empty_column
  note: effective_to is null on all rows (all current)
proposed_fields:
- grain
reviewed: false
---

# access_screen_fact_employee_access

Access screen: who (email) has which access type on which legal entity, SCD2.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `access_id` | long |  |  | `access_id` |
| `employee_email` | string |  |  | `employee_email` |
| `legal_entity_id` | long |  |  | `legal_entity_id` |
| `role_id` | long |  |  | `role_id` |
| `effective_from` | timestamp |  |  | `effective_from` |
| `effective_to` | timestamp |  |  | `effective_to` |
| `source_batch_id` | string |  |  | `source_batch_id` |
| `created_at` | timestamp |  |  | `created_at` |
| `updated_at` | timestamp |  |  | `updated_at` |

## Empty columns

Empty in every row: `effective_to`. Do not filter or group on them.
