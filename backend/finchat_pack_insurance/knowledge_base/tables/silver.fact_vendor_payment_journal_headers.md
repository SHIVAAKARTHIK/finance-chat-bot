---
name: fact_vendor_payment_journal_headers
schema: silver
layer: silver
domain: ap
type: table
status: active
purpose: Header of each vendor payment journal batch.
grain: one row per HASH_KEY (one vendor payment journal batch)
primary_key:
- HASH_KEY
entity_column: DATA_AREA_ID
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

# fact_vendor_payment_journal_headers

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `DATA_AREA_ID` | string |  |  | `DATA_AREA_ID` |
| `JOURNAL_BATCH_NUMBER` | string |  |  | `JOURNAL_BATCH_NUMBER` |
| `JOURNAL_NAME` | string |  |  | `JOURNAL_NAME` |
| `CHARGE_BEARER` | string |  |  | `CHARGE_BEARER` |
| `OVERRIDE_SALES_TAX` | string |  |  | `OVERRIDE_SALES_TAX` |
| `DESCRIPTION` | string |  |  | `DESCRIPTION` |
| `CATEGORY_PURPOSE` | string |  |  | `CATEGORY_PURPOSE` |
| `IS_POSTED` | string |  |  | `IS_POSTED` |
| `LOCAL_INSTRUMENT` | string |  |  | `LOCAL_INSTRUMENT` |
| `SERVICE_LEVEL` | string |  |  | `SERVICE_LEVEL` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
