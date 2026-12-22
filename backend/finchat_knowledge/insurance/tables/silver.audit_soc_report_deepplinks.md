---
name: audit_soc_report_deepplinks
schema: silver
layer: silver
domain: audit
type: table
status: active
purpose: Links to download the SOC 1 report and request the bridge letter.
grain: one row per HASH_KEY (one link)
primary_key:
- HASH_KEY
entity_column: null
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

# audit_soc_report_deepplinks

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `Name` | string |  |  | `Name` |
| `Link` | string |  |  | `Link` |
| `source_file_name` | string |  |  | `source_file_name` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
