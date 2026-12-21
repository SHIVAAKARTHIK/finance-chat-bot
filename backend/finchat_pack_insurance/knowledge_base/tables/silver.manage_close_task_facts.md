---
name: manage_close_task_facts
schema: silver
layer: silver
domain: recon
type: table
status: active
purpose: Close tasks with status and preparer used by the Manage the Close screen.
grain: one row per HASH_KEY (one close task)
primary_key:
- HASH_KEY
entity_column: CompanyKey
period_columns: []
pii_columns:
- TaskPreparer
- TaskPreparedByUsername
- TaskLastApprovedByUsername
- TaskAddedByUsername
- MDP_CREATED_BY
- MDP_MODIFIED_BY
- TaskPreparerName
- TaskApprover
- TaskApproverName
- TaskPreparedByName
- TaskLastApprovedByName
- TaskAddedByName
synonyms: []
built_from:
- adra_tasks_task_facts (likely)
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed:
- superseded_by
superseded_by:
- silver.adra_tasks_task_facts
---

# manage_close_task_facts

> Superseded: this table is a copy of ADRA data. Answers use the source of truth `silver.adra_tasks_task_facts` (decision 21 Nov 2026).

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `TaskKey` | long |  |  | `TaskKey` |
| `EngagementKey` | string |  |  | `EngagementKey` |
| `CompanyKey` | int |  |  | `CompanyKey` |
| `DepartmentKey` | int |  |  | `DepartmentKey` |
| `FrequencyKey` | int |  |  | `FrequencyKey` |
| `ExtraFieldsKey` | long |  |  | `ExtraFieldsKey` |
| `TaskListKey` | int |  |  | `TaskListKey` |
| `TaskSettingsKey` | long |  |  | `TaskSettingsKey` |
| `TeamKey` | int |  |  | `TeamKey` |
| `TaskId` | long |  |  | `TaskId` |
| `TaskCheckListItemFactKey` | long |  |  | `TaskCheckListItemFactKey` |
| `TaskPreparer` | string |  |  | `TaskPreparer` |
| `TaskPreparerName` | string |  |  | `TaskPreparerName` |
| `TaskApprover` | string |  |  | `TaskApprover` |
| `TaskApproverName` | string |  |  | `TaskApproverName` |
| `TaskStatus` | string |  |  | `TaskStatus` |
| `TaskApprovalStatus` | string |  |  | `TaskApprovalStatus` |
| `TaskIsFinalized` | boolean |  |  | `TaskIsFinalized` |
| `TaskFinalized` | timestamp |  |  | `TaskFinalized` |
| `TaskDueDateTime` | timestamp |  |  | `TaskDueDateTime` |
| `TaskReminderDateTime` | timestamp |  |  | `TaskReminderDateTime` |
| `TaskPreparedByName` | string |  |  | `TaskPreparedByName` |
| `TaskPreparedByUsername` | string |  |  | `TaskPreparedByUsername` |
| `TaskPreparedDateTime` | timestamp |  |  | `TaskPreparedDateTime` |
| `TaskLastApprovedByName` | string |  |  | `TaskLastApprovedByName` |
| `TaskLastApprovedByUsername` | string |  |  | `TaskLastApprovedByUsername` |
| `TaskApprovedDateTime` | timestamp |  |  | `TaskApprovedDateTime` |
| `TaskNumberOfRejects` | int |  |  | `TaskNumberOfRejects` |
| `TaskAddedByName` | string |  |  | `TaskAddedByName` |
| `TaskAddedByUsername` | string |  |  | `TaskAddedByUsername` |
| `TaskAddedDateTime` | timestamp |  |  | `TaskAddedDateTime` |
| `PrecedingTasks` | int |  |  | `PrecedingTasks` |
| `SucceedingTasks` | int |  |  | `SucceedingTasks` |
| `NotFinalizedPrecedingTasks` | int |  |  | `NotFinalizedPrecedingTasks` |
| `NotFinalizedSucceedingTasks` | int |  |  | `NotFinalizedSucceedingTasks` |
| `TaskActualCompletionTime` | int |  |  | `TaskActualCompletionTime` |
| `TaskNumberOfAttachments` | int |  |  | `TaskNumberOfAttachments` |
| `TaskIsChecklist` | boolean |  |  | `TaskIsChecklist` |
| `TaskChecklistCompleteness` | int |  |  | `TaskChecklistCompleteness` |
| `OffsetZeroDays` | int |  |  | `OffsetZeroDays` |
| `TaskLink` | string |  |  | `TaskLink` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
