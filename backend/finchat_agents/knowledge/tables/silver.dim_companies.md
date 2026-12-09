---
name: dim_companies
schema: silver
layer: silver
domain: gl
type: table
status: active
purpose: D365 companies (data areas) with names.
grain: one row per HASH_KEY (one company)
primary_key:
- HASH_KEY
entity_column: DATA_AREA
period_columns: []
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from: []
known_issues:
- code: empty_column
  note: KNOWN_AS, LANGUAGE_ID all null
proposed_fields:
- grain
- primary_key
reviewed: false
---

# dim_companies

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `DATA_AREA` | string |  |  | `DATA_AREA` |
| `NAME` | string |  |  | `NAME` |
| `KNOWN_AS` | string |  |  | `KNOWN_AS` |
| `LANGUAGE_ID` | string |  |  | `LANGUAGE_ID` |
| `PARTY_NUMBER` | string |  |  | `PARTY_NUMBER` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Empty columns

Empty in every row: `KNOWN_AS`, `LANGUAGE_ID`. Do not filter or group on them.
