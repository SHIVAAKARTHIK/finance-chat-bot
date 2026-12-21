---
name: pipeline_logs
schema: gold
layer: gold
domain: null
type: table
status: active
purpose: Records pipeline executions; source files; outcomes and failure reasons.
grain: one row per Process_ID (one pipeline execution)
primary_key:
- Process_ID
entity_column: null
period_columns:
- Execution_Date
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

# pipeline_logs

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `Process_ID` | string |  |  | `Process_ID` |
| `Pipeline_Name` | string |  |  | `Pipeline_Name` |
| `Source_System` | string |  |  | `Source_System` |
| `Execution_Date` | timestamp |  |  | `Execution_Date` |
| `Source_File_Name` | string |  |  | `Source_File_Name` |
| `Status` | string |  |  | `Status` |
| `Reason` | string |  |  | `Reason` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
