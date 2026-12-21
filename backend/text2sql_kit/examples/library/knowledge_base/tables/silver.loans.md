---
name: loans
catalog: __CATALOG__
schema: silver
layer: silver
domain: lending
type: fact
status: active
purpose: Books lent to members, one row per loan
grain: one row per loan
primary_key: [loan_id]
entity_column: branch
---

# loans

Books lent to members, one row per loan.

## Columns

| Column | Type | Meaning | Values | Expression |
|---|---|---|---|---|
| `loan_id` | int | Loan number |  | `loan_id` |
| `member_id` | int | Who borrowed the book |  | `member_id` |
| `branch` | string | Branch that lent it |  | `branch` |
| `due_date` | date | Last day to bring it back |  | `due_date` |
| `returned_on` | date | Day it came back; empty while the book is out |  | `returned_on` |
