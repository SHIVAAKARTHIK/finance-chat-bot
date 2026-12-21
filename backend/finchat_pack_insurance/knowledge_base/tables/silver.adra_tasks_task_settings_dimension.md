---
name: adra_tasks_task_settings_dimension
schema: silver
layer: silver
domain: recon
type: table
status: active
purpose: Task definitions (name; code; folder; procedure) for close tasks.
grain: one row per TASK_SETTING_KEY (one task definition, probably)
primary_key: []
entity_column: null
period_columns: []
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from: []
known_issues:
- code: duplicates
  note: 2 exact duplicate rows in the latest export (0.9%). Check duplicates at the grain before counting or summing; warn
    the user.
proposed_fields: []
reviewed: false
---

# adra_tasks_task_settings_dimension

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `TASK_SETTING_KEY` | string |  |  | `TASK_SETTING_KEY` |
| `ENGAGEMENT_KEY` | string |  |  | `ENGAGEMENT_KEY` |
| `TASK_NAME` | string |  |  | `TASK_NAME` |
| `TASK_CODE` | string |  |  | `TASK_CODE` |
| `TASK_FOLDER_NAME` | string |  |  | `TASK_FOLDER_NAME` |
| `TASK_FOLDER_PATH` | string |  |  | `TASK_FOLDER_PATH` |
| `TASK_DESCRIPTION` | string |  |  | `TASK_DESCRIPTION` |
| `TASK_PROCEDURE` | string |  |  | `TASK_PROCEDURE` |
| `TASK_TYPE` | string |  |  | `TASK_TYPE` |
| `TASK_IS_INTERNAL_CONTROL` | string |  |  | `TASK_IS_INTERNAL_CONTROL` |
| `TASK_NUMBER_OF_APPROVALS` | string |  |  | `TASK_NUMBER_OF_APPROVALS` |
| `TASK_REMINDER_DAYS` | string |  |  | `TASK_REMINDER_DAYS` |
| `TASK_EXPECTED_COMPLETION_TIME` | string |  |  | `TASK_EXPECTED_COMPLETION_TIME` |
| `TASK_LIBRARY_ATTACHMENTS` | string |  |  | `TASK_LIBRARY_ATTACHMENTS` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
