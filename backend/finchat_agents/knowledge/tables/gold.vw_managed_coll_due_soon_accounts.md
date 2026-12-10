---
name: vw_managed_coll_due_soon_accounts
schema: gold
layer: gold
domain: ar
type: view
status: active
purpose: Lists customer invoices approaching their due date for collection follow-up.
grain: one row per customer invoice
primary_key:
- invoice_number
entity_column: LEGAL_ENTITY
period_columns:
- Invoice_date
- Due_date
pii_columns:
- email
synonyms: []
built_from:
- fact_cust_trans_opens
- fact_cust_transactions
- fact_cust_table_bi_entities
known_issues: []
proposed_fields: []
reviewed: false
---

# vw_managed_coll_due_soon_accounts

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `Reference` | string |  |  | `Reference` |
| `Customer` | string |  |  | `Customer` |
| `invoice_number` | string |  |  | `invoice_number` |
| `Amount` | string |  |  | `Amount` |
| `Invoice_date` | string |  |  | `Invoice_date` |
| `Due_date` | string |  |  | `Due_date` |
| `Aging` | string |  |  | `Aging` |
| `Action` | string |  |  | `Action` |
| `email` | string |  |  | `email` |
| `LEGAL_ENTITY` | string |  |  | `LEGAL_ENTITY` |
