---
name: adra_tasks_task_facts
schema: silver
layer: silver
domain: recon
type: table
status: active
purpose: Month-end close tasks with status; preparer; approver and due dates.
grain: one row per TASK_KEY (one close task)
primary_key:
- TASK_KEY
entity_column: COMPANY_KEY
period_columns:
- TASK_DUE_DATE_TIME
- TASK_REMINDER_DATE_TIME
- TASK_PREPARED_DATE_TIME
- TASK_FINALIZED
pii_columns:
- TASK_PREPARER
- TASK_PREPARER_NAME
- TASK_APPROVER
- TASK_APPROVER_NAME
- TASK_PREPARED_BY_NAME
- TASK_PREPARED_BY_USERNAME
- TASK_LAST_APPROVED_BY_NAME
- TASK_LAST_APPROVED_BY_USERNAME
- TASK_ADDED_BY_NAME
- TASK_ADDED_BY_USERNAME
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

# adra_tasks_task_facts

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `TASK_KEY` | string |  |  | `TASK_KEY` |
| `ENGAGEMENT_KEY` | string |  |  | `ENGAGEMENT_KEY` |
| `COMPANY_KEY` | string |  |  | `COMPANY_KEY` |
| `DEPARTMENT_KEY` | string |  |  | `DEPARTMENT_KEY` |
| `FREQUENCY_KEY` | string |  |  | `FREQUENCY_KEY` |
| `EXTRA_FIELDS_KEY` | string |  |  | `EXTRA_FIELDS_KEY` |
| `TASK_LIST_KEY` | string |  |  | `TASK_LIST_KEY` |
| `TASK_SETTINGS_KEY` | string |  |  | `TASK_SETTINGS_KEY` |
| `TEAM_KEY` | string |  |  | `TEAM_KEY` |
| `TASK_ID` | string |  |  | `TASK_ID` |
| `TASK_CHECKLIST_ITEM_FACT_KEY` | string |  |  | `TASK_CHECKLIST_ITEM_FACT_KEY` |
| `TASK_PREPARER` | string |  |  | `TASK_PREPARER` |
| `TASK_PREPARER_NAME` | string |  |  | `TASK_PREPARER_NAME` |
| `TASK_APPROVER` | string |  |  | `TASK_APPROVER` |
| `TASK_APPROVER_NAME` | string |  |  | `TASK_APPROVER_NAME` |
| `TASK_STATUS` | string |  |  | `TASK_STATUS` |
| `TASK_APPROVAL_STATUS` | string |  |  | `TASK_APPROVAL_STATUS` |
| `TASK_IS_FINALIZED` | string |  |  | `TASK_IS_FINALIZED` |
| `TASK_FINALIZED` | string |  |  | `TASK_FINALIZED` |
| `TASK_DUE_DATE_TIME` | string |  |  | `TASK_DUE_DATE_TIME` |
| `TASK_REMINDER_DATE_TIME` | string |  |  | `TASK_REMINDER_DATE_TIME` |
| `TASK_PREPARED_BY_NAME` | string |  |  | `TASK_PREPARED_BY_NAME` |
| `TASK_PREPARED_BY_USERNAME` | string |  |  | `TASK_PREPARED_BY_USERNAME` |
| `TASK_PREPARED_DATE_TIME` | string |  |  | `TASK_PREPARED_DATE_TIME` |
| `TASK_LAST_APPROVED_BY_NAME` | string |  |  | `TASK_LAST_APPROVED_BY_NAME` |
| `TASK_LAST_APPROVED_BY_USERNAME` | string |  |  | `TASK_LAST_APPROVED_BY_USERNAME` |
| `TASK_APPROVED_DATE_TIME` | string |  |  | `TASK_APPROVED_DATE_TIME` |
| `TASK_NUMBER_OF_REJECTS` | string |  |  | `TASK_NUMBER_OF_REJECTS` |
| `TASK_ADDED_BY_NAME` | string |  |  | `TASK_ADDED_BY_NAME` |
| `TASK_ADDED_BY_USERNAME` | string |  |  | `TASK_ADDED_BY_USERNAME` |
| `TASK_ADDED_DATE_TIME` | string |  |  | `TASK_ADDED_DATE_TIME` |
| `PRECEDING_TASKS` | string |  |  | `PRECEDING_TASKS` |
| `SUCCEEDING_TASKS` | string |  |  | `SUCCEEDING_TASKS` |
| `NOT_FINALIZED_PRECEDING_TASKS` | string |  |  | `NOT_FINALIZED_PRECEDING_TASKS` |
| `NOT_FINALIZED_SUCCEEDING_TASKS` | string |  |  | `NOT_FINALIZED_SUCCEEDING_TASKS` |
| `TASK_ACTUAL_COMPLETION_TIME` | string |  |  | `TASK_ACTUAL_COMPLETION_TIME` |
| `TASK_NUMBER_OF_ATTACHMENTS` | string |  |  | `TASK_NUMBER_OF_ATTACHMENTS` |
| `TASK_IS_CHECKLIST` | string |  |  | `TASK_IS_CHECKLIST` |
| `TASK_CHECKLIST_COMPLETENESS` | string |  |  | `TASK_CHECKLIST_COMPLETENESS` |
| `OFFSET_ZERO_DAYS` | string |  |  | `OFFSET_ZERO_DAYS` |
| `TASK_LINK` | string |  |  | `TASK_LINK` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
