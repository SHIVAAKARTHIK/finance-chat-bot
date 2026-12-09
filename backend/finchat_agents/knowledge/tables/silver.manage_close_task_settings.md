---
name: manage_close_task_settings
schema: silver
layer: silver
domain: recon
type: table
status: active
purpose: Close task definitions (name; code; folder; procedure) for the Manage the Close screen.
grain: one row per HASH_KEY (one task definition)
primary_key:
- HASH_KEY
entity_column: null
period_columns: []
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from:
- adra_tasks_task_settings_dimension (likely)
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed:
- superseded_by
superseded_by:
- silver.adra_tasks_task_settings_dimension
---

# manage_close_task_settings

> Superseded: this table is a copy of ADRA data. Answers use the source of truth `silver.adra_tasks_task_settings_dimension` (decision 21 Nov 2026).

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `TaskSettingKey` | long |  |  | `TaskSettingKey` |
| `EngagementKey` | string |  |  | `EngagementKey` |
| `TaskName` | string |  |  | `TaskName` |
| `TaskCode` | string |  |  | `TaskCode` |
| `TaskFolderName` | string |  |  | `TaskFolderName` |
| `TaskFolderPath` | string |  |  | `TaskFolderPath` |
| `TaskDescription` | string |  |  | `TaskDescription` |
| `TaskProcedure` | string |  |  | `TaskProcedure` |
| `TaskType` | string |  |  | `TaskType` |
| `TaskIsInternalControl` | boolean |  |  | `TaskIsInternalControl` |
| `TaskNumberOfApprovals` | int |  |  | `TaskNumberOfApprovals` |
| `TaskReminderDays` | int |  |  | `TaskReminderDays` |
| `TaskExpectedCompletionTime` | int |  |  | `TaskExpectedCompletionTime` |
| `TaskLibraryAttachments` | int |  |  | `TaskLibraryAttachments` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
