---
name: fact_customer_payment_journal_headers
schema: silver
layer: silver
domain: ar
type: table
status: active
purpose: Header of each customer payment journal batch (name; posted flag).
grain: one row per HASH_KEY (one customer payment journal batch)
primary_key:
- HASH_KEY
entity_column: dataAreaId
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

# fact_customer_payment_journal_headers

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `dataAreaId` | string |  |  | `dataAreaId` |
| `JournalBatchNumber` | string |  |  | `JournalBatchNumber` |
| `JournalName` | string |  |  | `JournalName` |
| `OverrideSalesTax` | string |  |  | `OverrideSalesTax` |
| `Description` | string |  |  | `Description` |
| `IsPosted` | string |  |  | `IsPosted` |
| `source_file_name` | string |  |  | `source_file_name` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
