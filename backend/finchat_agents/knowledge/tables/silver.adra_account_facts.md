---
name: adra_account_facts
schema: silver
layer: silver
domain: recon
type: fact
status: active
purpose: 'Account reconciliations: one row per account per legal entity per period, with workflow status, finalized flag,
  balances, unidentified (unreconciled) balances, documents and rejections.'
grain: one row per account reconciliation (ACCOUNT_KEY, ENGAGEMENT_KEY, LEGAL_ENTITY_KEY, PERIOD_KEY)
primary_key:
- ACCOUNT_KEY
- ENGAGEMENT_KEY
- LEGAL_ENTITY_KEY
- PERIOD_KEY
entity_column: LEGAL_ENTITY_KEY
period_columns:
- PERIOD_KEY
pii_columns:
- PREPARER_NAME
- APPROVER_NAME
- PREPARED_BY_NAME
- APPROVED_BY_NAME
- PREPARER_USERNAME
- APPROVER_USERNAME
- REVIEWER_USERNAME
- REVIEWER_NAME
- ASSIGNED_TO_USERNAME
- ASSIGNED_TO_NAME
- PREPARED_BY_USERNAME
- APPROVED_BY_USERNAME
- REVIEWED_BY_NAME
- REVIEWED_BY_USERNAME
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms:
- reconciliations
- account reconciliations
- account balances
- recon
- reconciliation status
- unreconciled
known_issues:
- code: all_string_columns
  note: Every column is stored as STRING. Cast numbers and dates; compare text with trim() and lower().
- code: orphans
  note: Some rows have a LEGAL_ENTITY_KEY with no row in adra_legal_entity_dimensions; an inner join to that table drops them.
    Join it only to filter or label by company.
reviewed: true
proposed_fields: []
---

# adra_account_facts

Account reconciliations: one row per account per legal entity per period, with workflow status, finalized flag,
balances, unidentified (unreconciled) balances, documents and rejections.

> All columns are stored as text (STRING). Cast numbers and dates as shown in *SQL expression*; compare text with `trim()` and `lower()`.
> The user names an entity by code or name (e.g. "100-Northwind") and a period by label (e.g. "Feb 25"): join
> `adra_legal_entity_dimensions` (ENTITY_CODE / ENTITY_NAME) and `adra_period_dimensions` (PERIOD_NAME) to filter.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `ACCOUNT_KEY` | string | Account key (join to adra_account_dimensions with the full key). |  | `trim(ACCOUNT_KEY)` |
| `ENGAGEMENT_KEY` | string | Engagement key (part of every ADRA join key). |  | `trim(ENGAGEMENT_KEY)` |
| `LEGAL_ENTITY_KEY` | string | Legal entity key (join to adra_legal_entity_dimensions for code and name). |  | `trim(LEGAL_ENTITY_KEY)` |
| `PERIOD_KEY` | string | Period key (join to adra_period_dimensions for the period label). |  | `trim(PERIOD_KEY)` |
| `ACCOUNT_STATUS` | string | Reconciliation workflow status. Values may carry trailing spaces: compare with trim() and case-insensitively. | status, reconciliation status, account status, workflow status | `trim(ACCOUNT_STATUS)` |
| `IS_FINALIZED` | boolean | Reconciliation closed for the period. Independent of ACCOUNT_STATUS. | finalized, finalised, closed, completed, pending closure, unfinished | `lower(trim(IS_FINALIZED)) = 'true'` |
| `IS_CARRIED_FORWARD` | boolean | Carried forward from the previous period. | carried forward | `lower(trim(IS_CARRIED_FORWARD)) = 'true'` |
| `BALANCE` | decimal | GL balance in the company's own currency. Point-in-time per period: never sum across periods; across companies use BALANCE_ENGAGEMENT. | balance, account balance, gl balance | `TRY_CAST(BALANCE AS DECIMAL(38,2))` |
| `BALANCE_ABS` | decimal | Absolute GL balance (use for "largest balance"). | absolute balance, largest balance | `TRY_CAST(BALANCE_ABS AS DECIMAL(38,2))` |
| `UNIDENTIFIED_BALANCE` | decimal | Unidentified (unreconciled) difference in the company's own currency: GL balance not supported by reconciling items. Point-in-time. | unidentified balance, unreconciled difference, unexplained difference | `TRY_CAST(UNIDENTIFIED_BALANCE AS DECIMAL(38,2))` |
| `UNIDENTIFIED_BALANCE_ABS` | decimal | Absolute unidentified balance; use for one company's totals and "largest difference". | absolute unidentified balance, total unidentified | `TRY_CAST(UNIDENTIFIED_BALANCE_ABS AS DECIMAL(38,2))` |
| `NO_OF_DOCUMENTS` | integer | Number of supporting documents attached (NULL counts as 0). | documents, supporting documents, evidence | `TRY_CAST(NO_OF_DOCUMENTS AS INT)` |
| `NO_OF_REJECTS` | integer | Number of times the reconciliation was rejected (NULL counts as 0). | rejections, rejects, rejected | `TRY_CAST(NO_OF_REJECTS AS INT)` |
| `PREPARER_NAME` | string | Assigned preparer (person). PII: masked unless the role may see personal data; never filter or group by it. | preparer, assigned preparer | `trim(PREPARER_NAME)` |
| `APPROVER_NAME` | string | Assigned approver (person). PII. | approver, assigned approver, reviewer | `trim(APPROVER_NAME)` |
| `PREPARED_BY_NAME` | string | Person who actually prepared it. PII. | prepared by | `trim(PREPARED_BY_NAME)` |
| `APPROVED_BY_NAME` | string | Person who actually approved it. PII. | approved by | `trim(APPROVED_BY_NAME)` |
| `PREPARED_DATE` | timestamp | When it was prepared (NULL = not prepared). | prepared date, prepared on | `TRY_CAST(PREPARED_DATE AS TIMESTAMP)` |
| `APPROVED_DATE` | timestamp | When it was approved (NULL = not approved yet). | approved date, approved on | `TRY_CAST(APPROVED_DATE AS TIMESTAMP)` |
| `FISCAL_YEAR_PERIOD_KEY` | string |  |  | `FISCAL_YEAR_PERIOD_KEY` |
| `PREPARER_USERNAME` | string |  |  | `PREPARER_USERNAME` |
| `APPROVER_USERNAME` | string |  |  | `APPROVER_USERNAME` |
| `REVIEWER_USERNAME` | string |  |  | `REVIEWER_USERNAME` |
| `REVIEWER_NAME` | string |  |  | `REVIEWER_NAME` |
| `ASSIGNED_TO_USERNAME` | string |  |  | `ASSIGNED_TO_USERNAME` |
| `ASSIGNED_TO_NAME` | string |  |  | `ASSIGNED_TO_NAME` |
| `ACCOUNT_STATUS_REASON` | string |  |  | `ACCOUNT_STATUS_REASON` |
| `BALANCER_ACCOUNT_URL` | string | Link that opens the account in ADRA. | ADRA link | `BALANCER_ACCOUNT_URL` |
| `ACCOUNT_CREATED_IN_PERIOD` | string |  |  | `ACCOUNT_CREATED_IN_PERIOD` |
| `NO_OF_PREPARERS` | string |  |  | `NO_OF_PREPARERS` |
| `NO_OF_APPROVERS` | string |  |  | `NO_OF_APPROVERS` |
| `NO_OF_REVIEWERS` | string |  |  | `NO_OF_REVIEWERS` |
| `BALANCE_ENGAGEMENT` | decimal | GL balance in the engagement currency: use to add across companies. |  | `TRY_CAST(BALANCE_ENGAGEMENT AS DECIMAL(38,2))` |
| `BALANCE_ENGAGEMENT_ABS` | decimal | Absolute GL balance in the engagement currency. |  | `TRY_CAST(BALANCE_ENGAGEMENT_ABS AS DECIMAL(38,2))` |
| `UNIDENTIFIED_BALANCE_ENGAGEMENT` | decimal | Unidentified balance in the engagement currency (signed). |  | `TRY_CAST(UNIDENTIFIED_BALANCE_ENGAGEMENT AS DECIMAL(38,2))` |
| `UNIDENTIFIED_BALANCE_ENGAGEMENT_ABS` | decimal | Absolute unidentified balance in the engagement currency: use for totals across companies. |  | `TRY_CAST(UNIDENTIFIED_BALANCE_ENGAGEMENT_ABS AS DECIMAL(38,2))` |
| `STATUS_COMMENT` | string |  |  | `STATUS_COMMENT` |
| `ACCOUNT_PURPOSE` | string |  |  | `ACCOUNT_PURPOSE` |
| `ACCOUNT_PROCEDURE` | string |  |  | `ACCOUNT_PROCEDURE` |
| `EXTRA_FIELD_01` | string |  |  | `EXTRA_FIELD_01` |
| `EXTRA_FIELD_02` | string |  |  | `EXTRA_FIELD_02` |
| `EXTRA_FIELD_03` | string |  |  | `EXTRA_FIELD_03` |
| `EXTRA_FIELD_04` | string |  |  | `EXTRA_FIELD_04` |
| `EXTRA_FIELD_05` | string |  |  | `EXTRA_FIELD_05` |
| `EXTRA_FIELD_06` | string |  |  | `EXTRA_FIELD_06` |
| `EXTRA_FIELD_07` | string |  |  | `EXTRA_FIELD_07` |
| `EXTRA_FIELD_08` | string |  |  | `EXTRA_FIELD_08` |
| `EXTRA_FIELD_09` | string |  |  | `EXTRA_FIELD_09` |
| `EXTRA_FIELD_10` | string |  |  | `EXTRA_FIELD_10` |
| `ACCOUNT_PERIOD_COMMENT_KEY` | string |  |  | `ACCOUNT_PERIOD_COMMENT_KEY` |
| `ACCOUNT_PERIOD_TRANSACTION_KEY` | string |  |  | `ACCOUNT_PERIOD_TRANSACTION_KEY` |
| `PREPARED_BY_USERNAME` | string |  |  | `PREPARED_BY_USERNAME` |
| `APPROVED_BY_USERNAME` | string |  |  | `APPROVED_BY_USERNAME` |
| `REVIEWED_BY_NAME` | string |  |  | `REVIEWED_BY_NAME` |
| `REVIEWED_BY_USERNAME` | string |  |  | `REVIEWED_BY_USERNAME` |
| `REVIEWED_DATE` | string |  |  | `REVIEWED_DATE` |
| `REJECTED_DATE` | string |  |  | `REJECTED_DATE` |
| `BALANCE_UPDATED_DATE` | string |  |  | `BALANCE_UPDATED_DATE` |
| `ACCOUNT_STATUS_COMMENTS` | string |  |  | `ACCOUNT_STATUS_COMMENTS` |
| `ACCOUNT_STATUS_REASON_TEXT` | string |  |  | `ACCOUNT_STATUS_REASON_TEXT` |
| `REVIEW_COMMENT` | string |  |  | `REVIEW_COMMENT` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Empty columns

Empty in every row: `ACCOUNT_PURPOSE`, `ACCOUNT_PROCEDURE`, `EXTRA_FIELD_01`, `EXTRA_FIELD_02`, `EXTRA_FIELD_03`, `EXTRA_FIELD_04`, `EXTRA_FIELD_05`, `EXTRA_FIELD_06`, `EXTRA_FIELD_07`, `EXTRA_FIELD_08`, `EXTRA_FIELD_09`, `EXTRA_FIELD_10`, `REVIEWED_BY_NAME`, `REVIEWED_BY_USERNAME`, `REVIEWED_DATE`, `REJECTED_DATE`, `ACCOUNT_STATUS_COMMENTS`, `ACCOUNT_STATUS_REASON_TEXT`, `REVIEW_COMMENT`. Do not filter or group on them.

## Joins (approved, use the full key)

| Join | To table | Cardinality |
|---|---|---|
| `account_fact_to_account` | `adra_account_dimensions` | many-to-one |
| `account_fact_to_period` | `adra_period_dimensions` | many-to-one |
| `account_fact_to_legal_entity` | `adra_legal_entity_dimensions` | many-to-one |

Join conditions are in `joins.yaml`.

## Named metrics

| Metric | Meaning | SQL | Additivity |
|---|---|---|---|
| `account_count` | Number of account reconciliations. | `COUNT(*)` | additive |
| `finalized_count` | Reconciliations finalized. | `SUM(CASE WHEN lower(trim(IS_FINALIZED)) = 'true' THEN 1 ELSE 0 END)` | additive |
| `not_finalized_count` | Reconciliations pending closure. | `SUM(CASE WHEN lower(trim(IS_FINALIZED)) = 'false' THEN 1 ELSE 0 END)` | additive |
| `pct_finalized` | Share finalized, in percent. | `100.0 * SUM(CASE WHEN lower(trim(IS_FINALIZED)) = 'true' THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)` | non additive |
| `total_balance` | Total GL balance of ONE company. Add across accounts within ONE period, never across periods. | `SUM(TRY_CAST(BALANCE AS DECIMAL(38,2)))` | semi additive (period) |
| `total_unidentified_balance_abs` | Total absolute unidentified balance of ONE company. | `SUM(TRY_CAST(UNIDENTIFIED_BALANCE_ABS AS DECIMAL(38,2)))` | semi additive (period) |
| `total_unidentified_abs_all_companies` | Total absolute unidentified balance of several companies, engagement currency. | `SUM(TRY_CAST(UNIDENTIFIED_BALANCE_ENGAGEMENT_ABS AS DECIMAL(38,2)))` | semi additive (period) |
| `accounts_without_documents` | Reconciliations with no supporting documents. | `SUM(CASE WHEN coalesce(TRY_CAST(NO_OF_DOCUMENTS AS INT), 0) = 0 THEN 1 ELSE 0 END)` | additive |

## Notes

- Status and finalized are different questions: an account can be Approved and still not finalized.
- "Who approved" = APPROVED_BY_NAME with APPROVED_DATE; if APPROVED_DATE is NULL nobody has approved it yet
  (APPROVER_NAME is only the assigned approver).
- Amounts without ENGAGEMENT in their name are in each company's own currency: do not add them across companies.
- No due date is stored for a reconciliation.
- Verified examples for this table are in `examples.yaml`.
