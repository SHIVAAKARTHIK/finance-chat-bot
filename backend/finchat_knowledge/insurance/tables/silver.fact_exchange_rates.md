---
name: fact_exchange_rates
schema: silver
layer: silver
domain: gl
type: table
status: active
purpose: Currency exchange rates by rate type and validity dates.
grain: one row per HASH_KEY (one rate for a currency pair and date range)
primary_key:
- HASH_KEY
entity_column: null
period_columns:
- START_DATE
- END_DATE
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

# fact_exchange_rates

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `RATE_TYPE_NAME` | string |  |  | `RATE_TYPE_NAME` |
| `FROM_CURRENCY` | string |  |  | `FROM_CURRENCY` |
| `TO_CURRENCY` | string |  |  | `TO_CURRENCY` |
| `START_DATE` | string |  |  | `START_DATE` |
| `RATE` | string |  |  | `RATE` |
| `END_DATE` | string |  |  | `END_DATE` |
| `CONVERSION_FACTOR` | string |  |  | `CONVERSION_FACTOR` |
| `RATE_TYPE_DESCRIPTION` | string |  |  | `RATE_TYPE_DESCRIPTION` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
