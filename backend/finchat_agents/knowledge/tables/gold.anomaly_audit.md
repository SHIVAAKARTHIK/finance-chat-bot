---
name: anomaly_audit
schema: gold
layer: gold
domain: audit
type: table
status: active
purpose: Flags anomalies in insurance and expense transactions for data-quality review.
grain: one row per HASH_KEY (one flagged or evaluated source transaction)
primary_key:
- HASH_KEY
entity_column: null
period_columns:
- TRANSACTION_DATE
- ACCOUNTING_DATE
- EFFECTIVE_DATE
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

# anomaly_audit

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `SOURCE_SYSTEM_ID` | string |  |  | `SOURCE_SYSTEM_ID` |
| `TRANSACTION_REFERENCE_NO` | string |  |  | `TRANSACTION_REFERENCE_NO` |
| `POLICY_VERSION` | string |  |  | `POLICY_VERSION` |
| `RISK_UNIQUE_ID` | string |  |  | `RISK_UNIQUE_ID` |
| `COVERAGE_NUMBER` | string |  |  | `COVERAGE_NUMBER` |
| `TRANSACTION_DATE` | date |  |  | `TRANSACTION_DATE` |
| `SEQUENCE` | int |  |  | `SEQUENCE` |
| `ACCOUNTING_DATE` | date |  |  | `ACCOUNTING_DATE` |
| `EFFECTIVE_DATE` | date |  |  | `EFFECTIVE_DATE` |
| `BUSINESS_EVENT` | string |  |  | `BUSINESS_EVENT` |
| `BUSINESS_SUB_EVENT` | string |  |  | `BUSINESS_SUB_EVENT` |
| `PERCENT_EARNED_INCEPTION` | int |  |  | `PERCENT_EARNED_INCEPTION` |
| `AMOUNT` | decimal |  |  | `AMOUNT` |
| `COMMISSION_AMOUNT` | decimal |  |  | `COMMISSION_AMOUNT` |
| `TERM_AMOUNT` | decimal |  |  | `TERM_AMOUNT` |
| `COMMISSION_RATE` | decimal |  |  | `COMMISSION_RATE` |
| `ITEM_CODE` | string |  |  | `ITEM_CODE` |
| `RATE_CATEGORY` | string |  |  | `RATE_CATEGORY` |
| `CLASS_CODE` | int |  |  | `CLASS_CODE` |
| `OPERATOR_UNIQUE_ID` | string |  |  | `OPERATOR_UNIQUE_ID` |
| `source_file_name` | string |  |  | `source_file_name` |
| `timestamp` | date |  |  | `timestamp` |
| `DQ_RULE` | string |  |  | `DQ_RULE` |
| `anomaly_type` | string |  |  | `anomaly_type` |
| `anomaly_flag` | string |  |  | `anomaly_flag` |
| `ANOMALY_AMOUNT` | decimal |  |  | `ANOMALY_AMOUNT` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Empty columns

Empty in every row: `RATE_CATEGORY`, `OPERATOR_UNIQUE_ID`. Do not filter or group on them.
