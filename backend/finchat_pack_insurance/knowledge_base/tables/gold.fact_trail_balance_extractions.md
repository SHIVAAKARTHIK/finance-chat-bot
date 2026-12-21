---
name: fact_trail_balance_extractions
schema: gold
layer: gold
domain: gl
type: view
status: active
purpose: Consolidated trial-balance amounts by company and balance description.
grain: one row per company and trial-balance description
primary_key:
- COMPANY
- DESCRIPTION
entity_column: COMPANY
period_columns: []
pii_columns: []
synonyms: []
built_from:
- fact_trail_balance_extractions
known_issues: []
proposed_fields: []
reviewed: false
---

# fact_trail_balance_extractions

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `COMPANY` | string |  |  | `COMPANY` |
| `LEGAL_ENTITY` | string |  |  | `LEGAL_ENTITY` |
| `DESCRIPTION` | string |  |  | `DESCRIPTION` |
| `AMOUNT` | double |  |  | `AMOUNT` |
