---
name: adra_tasks_task_period_dimension
schema: silver
layer: silver
domain: recon
type: table
status: active
purpose: Calendar periods used by close tasks.
grain: one row per PERIOD_KEY (one period)
primary_key:
- PERIOD_KEY
entity_column: null
period_columns:
- PERIOD_NAME
- PERIOD_START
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

# adra_tasks_task_period_dimension

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `PERIOD_KEY` | string |  |  | `PERIOD_KEY` |
| `FISCAL_YEAR_PERIOD_GUID` | string |  |  | `FISCAL_YEAR_PERIOD_GUID` |
| `PERIOD_CODE` | string |  |  | `PERIOD_CODE` |
| `PERIOD_NAME` | string |  |  | `PERIOD_NAME` |
| `PERIOD_SEQUENCE` | string |  |  | `PERIOD_SEQUENCE` |
| `PERIOD_START` | string |  |  | `PERIOD_START` |
| `PERIOD_END` | string |  |  | `PERIOD_END` |
| `PERIOD_FREQUENCY` | string |  |  | `PERIOD_FREQUENCY` |
| `ACTIVE` | string |  |  | `ACTIVE` |
| `PERIOD_CREATED_DATE` | string |  |  | `PERIOD_CREATED_DATE` |
| `FISCAL_YEAR_KEY` | string |  |  | `FISCAL_YEAR_KEY` |
| `FISCAL_YEAR_GUID` | string |  |  | `FISCAL_YEAR_GUID` |
| `FISCAL_YEAR_NAME` | string |  |  | `FISCAL_YEAR_NAME` |
| `FISCAL_YEAR_START` | string |  |  | `FISCAL_YEAR_START` |
| `FISCAL_YEAR_END` | string |  |  | `FISCAL_YEAR_END` |
| `ENGAGEMENT_ID` | string |  |  | `ENGAGEMENT_ID` |
| `ENGAGEMENT_KEY` | string |  |  | `ENGAGEMENT_KEY` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
