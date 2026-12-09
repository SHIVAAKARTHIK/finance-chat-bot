---
name: access_screen_dim_employee
schema: silver
layer: silver
domain: controls
type: table
status: active
purpose: People (managers and reportees) in the access review with department; history kept by effective dates.
grain: one row per employee_email + effective_from (one person version)
primary_key:
- employee_email
- effective_from
entity_column: null
period_columns:
- effective_from
- effective_to
pii_columns:
- employee_email
- employee_name
synonyms: []
built_from: []
known_issues:
- code: empty_column
  note: effective_to is null on all rows (all current)
proposed_fields:
- grain
reviewed: false
---

# access_screen_dim_employee

Access screen: people (managers + reportees), SCD2 on email. Current row = effective_to IS NULL.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `employee_email` | string |  |  | `employee_email` |
| `employee_name` | string |  |  | `employee_name` |
| `department` | string |  |  | `department` |
| `row_hash` | string |  |  | `row_hash` |
| `effective_from` | timestamp |  |  | `effective_from` |
| `effective_to` | timestamp |  |  | `effective_to` |
| `source_batch_id` | string |  |  | `source_batch_id` |
| `created_at` | timestamp |  |  | `created_at` |
| `updated_at` | timestamp |  |  | `updated_at` |

## Empty columns

Empty in every row: `effective_to`. Do not filter or group on them.
