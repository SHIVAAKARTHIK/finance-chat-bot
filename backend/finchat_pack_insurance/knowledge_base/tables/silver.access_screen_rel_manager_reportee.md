---
name: access_screen_rel_manager_reportee
schema: silver
layer: silver
domain: controls
type: table
status: active
purpose: Maps each manager to their reportees for access certification.
grain: one row per relationship_id (one manager-reportee link)
primary_key:
- relationship_id
entity_column: null
period_columns:
- effective_from
- effective_to
pii_columns:
- manager_email
- reportee_email
synonyms: []
built_from: []
known_issues:
- code: empty_column
  note: effective_to is null on all rows (all current)
proposed_fields:
- grain
reviewed: false
---

# access_screen_rel_manager_reportee

Access screen: manager -> reportee link (email), SCD2.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `relationship_id` | long |  |  | `relationship_id` |
| `manager_email` | string |  |  | `manager_email` |
| `reportee_email` | string |  |  | `reportee_email` |
| `effective_from` | timestamp |  |  | `effective_from` |
| `effective_to` | timestamp |  |  | `effective_to` |
| `source_batch_id` | string |  |  | `source_batch_id` |
| `created_at` | timestamp |  |  | `created_at` |
| `updated_at` | timestamp |  |  | `updated_at` |

## Empty columns

Empty in every row: `effective_to`. Do not filter or group on them.
