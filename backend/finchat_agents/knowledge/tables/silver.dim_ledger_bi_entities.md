---
name: dim_ledger_bi_entities
schema: silver
layer: silver
domain: gl
type: table
status: active
purpose: D365 ledger setup per legal entity (currencies; chart of accounts).
grain: one row per source_key (one ledger)
primary_key:
- source_key
entity_column: name
period_columns: []
pii_columns: []
synonyms: []
built_from: []
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed: false
---

# dim_ledger_bi_entities

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `name` | string |  |  | `name` |
| `reporting_currency` | string |  |  | `reporting_currency` |
| `fiscal_calendar` | string |  |  | `fiscal_calendar` |
| `budget_exchange_rate_type` | string |  |  | `budget_exchange_rate_type` |
| `accounting_currency` | string |  |  | `accounting_currency` |
| `is_budget_control_enabled` | string |  |  | `is_budget_control_enabled` |
| `chart_of_accounts` | string |  |  | `chart_of_accounts` |
| `description` | string |  |  | `description` |
| `source_key` | string |  |  | `source_key` |
| `default_exchange_rate_type` | string |  |  | `default_exchange_rate_type` |
| `reporting_currency_exchange_rate_type` | string |  |  | `reporting_currency_exchange_rate_type` |
| `primary_for_legal_entity` | string |  |  | `primary_for_legal_entity` |
