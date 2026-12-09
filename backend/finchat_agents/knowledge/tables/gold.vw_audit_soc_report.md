---
name: vw_audit_soc_report
schema: gold
layer: gold
domain: audit
type: view
status: active
purpose: Summarizes the SOC 1 report; coverage period; opinion and exceptions.
grain: one row per HASH_KEY (one SOC report)
primary_key:
- Period_covered
- Issued
entity_column: HASH_KEY
period_columns: []
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from:
- audit_soc_report
known_issues: []
proposed_fields:
- entity_column
- grain
reviewed: false
---

# vw_audit_soc_report

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `Report` | string |  |  | `Report` |
| `Period_covered` | string |  |  | `Period_covered` |
| `Opinion` | string |  |  | `Opinion` |
| `Issued` | date |  |  | `Issued` |
| `Control_exceptions` | string |  |  | `Control_exceptions` |
| `Bridge_letter` | string |  |  | `Bridge_letter` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |
