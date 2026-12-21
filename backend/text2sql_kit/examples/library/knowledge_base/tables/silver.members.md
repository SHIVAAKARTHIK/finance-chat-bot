---
name: members
catalog: __CATALOG__
schema: silver
layer: silver
domain: lending
type: dim
status: active
purpose: People with a library card
grain: one row per member
primary_key: [member_id]
pii_columns: [full_name, email]
---

# members

People with a library card.

## Columns

| Column | Type | Meaning | Values | Expression |
|---|---|---|---|---|
| `member_id` | int | Member number |  | `member_id` |
| `full_name` | string | Name of the member |  | `full_name` |
| `email` | string | Email address |  | `email` |
| `age_group` | string | child, adult or senior |  | `age_group` |
