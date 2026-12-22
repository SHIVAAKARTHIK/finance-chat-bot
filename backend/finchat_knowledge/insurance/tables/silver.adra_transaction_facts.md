---
name: adra_transaction_facts
schema: silver
layer: silver
domain: recon
type: fact
status: active
purpose: 'ADRA reconciling items (transactions) per account, legal entity and period: transaction type, status, amount, age
  in days and ageing bucket.'
grain: one row per reconciling item (HASH_KEY)
primary_key:
- HASH_KEY
entity_column: LEGAL_ENTITY_KEY
period_columns:
- PERIOD_KEY
pii_columns:
- ITEM_ADDED_BY_NAME
- ITEM_ADDED_BY_USERNAME
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms:
- transactions
- transaction
- reconciling items
- open items
- items
- ageing
- aging
- transaction age
- oldest item
known_issues:
- code: all_string_columns
  note: Every column is stored as STRING. Cast numbers and dates; CURRENCY is a code, not a number.
reviewed: true
proposed_fields: []
---

# adra_transaction_facts

ADRA reconciling items (transactions) per account, legal entity and period: transaction type, status, amount,
age in days and ageing bucket.

> All columns are stored as text (STRING). Filter entity and period through `adra_legal_entity_dimensions` and
> `adra_period_dimensions`, and account number through `adra_account_dimensions`, always with the full key.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `HASH_KEY` | string | Row key (one row per transaction). |  | `trim(HASH_KEY)` |
| `ACCOUNT_KEY` | string | Account key (join to adra_account_dimensions with the full key). |  | `trim(ACCOUNT_KEY)` |
| `ENGAGEMENT_KEY` | string | Engagement key. |  | `trim(ENGAGEMENT_KEY)` |
| `LEGAL_ENTITY_KEY` | string | Legal entity key. |  | `trim(LEGAL_ENTITY_KEY)` |
| `PERIOD_KEY` | string | Period key. |  | `trim(PERIOD_KEY)` |
| `TRANSACTION_TYPE` | string | Transaction type (not the status). | transaction type, type | `trim(TRANSACTION_TYPE)` |
| `TRANSACTION_STATUS` | string | Transaction status. 'Not Set' is a placeholder, not a real status. | transaction status | `trim(TRANSACTION_STATUS)` |
| `AMOUNT` | decimal | Signed amount converted into the company's own currency (TRANSACTION_AMOUNT times CURRENCY_RATE). Add only within one company. | amount, transaction amount | `TRY_CAST(AMOUNT AS DECIMAL(38,2))` |
| `AMOUNT_ABS` | decimal | Absolute amount (gross) in the company's own currency. Add only within one company. | absolute amount, gross amount | `TRY_CAST(AMOUNT_ABS AS DECIMAL(38,2))` |
| `AGE_DAYS` | integer | Age of the item in days (MAX for "oldest"). | age, age in days, days old, oldest | `TRY_CAST(AGE_DAYS AS INT)` |
| `AGE_GROUP` | string | Ageing bucket, e.g. '0-30 Days'. | age group, aging bucket, ageing bucket | `trim(AGE_GROUP)` |
| `ITEM_CREATED_DATE` | timestamp | When the item was created. | created date | `TRY_CAST(ITEM_CREATED_DATE AS TIMESTAMP)` |
| `ITEM_ADDED_BY_NAME` | string | Person who added the item. PII. | added by | `trim(ITEM_ADDED_BY_NAME)` |
| `CURRENCY` | string | Transaction currency code (identifier, not a number). | currency | `trim(CURRENCY)` |
| `TRANSACTION_KEY` | string |  |  | `TRANSACTION_KEY` |
| `REFERENCE_JOURNAL_NUMBER` | string |  |  | `REFERENCE_JOURNAL_NUMBER` |
| `FISCAL_YEAR_PERIOD_KEY` | string |  |  | `FISCAL_YEAR_PERIOD_KEY` |
| `ITEM_ADDED_BY_USERNAME` | string |  |  | `ITEM_ADDED_BY_USERNAME` |
| `ACCOUNT_STATUS` | string |  |  | `ACCOUNT_STATUS` |
| `ACCOUNT_IS_FINALIZED` | string |  |  | `ACCOUNT_IS_FINALIZED` |
| `ACCOUNT_IS_CARRIED_FORWARD` | string |  |  | `ACCOUNT_IS_CARRIED_FORWARD` |
| `ACCOUNT_BALANCE` | string |  |  | `ACCOUNT_BALANCE` |
| `ACCOUNT_UNIDENTIFIED_BALANCE` | string |  |  | `ACCOUNT_UNIDENTIFIED_BALANCE` |
| `ACCOUNT_BALANCE_ENGAGEMENT` | string |  |  | `ACCOUNT_BALANCE_ENGAGEMENT` |
| `ACCOUNT_UNIDENTIFIED_BALANCE_ENGAGEMENT` | string |  |  | `ACCOUNT_UNIDENTIFIED_BALANCE_ENGAGEMENT` |
| `BOOOKING_DATE` | string |  |  | `BOOOKING_DATE` |
| `TEXT` | string |  |  | `TEXT` |
| `CURRENCY_RATE` | string | Rate from the item's currency into the company's currency. | exchange rate | `CURRENCY_RATE` |
| `TRANSACTION_AMOUNT` | decimal | Signed amount in the item's own currency. Add only within one CURRENCY_NAME. | original currency amount | `TRY_CAST(TRANSACTION_AMOUNT AS DECIMAL(38,2))` |
| `CURRENCY_NAME` | string | Name of the item's own currency. | item currency | `trim(CURRENCY_NAME)` |
| `COUNT_OF_ATTACHMENTS` | string |  |  | `COUNT_OF_ATTACHMENTS` |
| `ACCOUNT_PERIOD_TRANSACTION_KEY` | string |  |  | `ACCOUNT_PERIOD_TRANSACTION_KEY` |
| `ENGAGEMENT_GUID` | string |  |  | `ENGAGEMENT_GUID` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Joins (approved, use the full key)

| Join | To table | Cardinality |
|---|---|---|
| `transaction_fact_to_account` | `adra_account_dimensions` | many-to-one |
| `transaction_fact_to_period` | `adra_period_dimensions` | many-to-one |
| `transaction_fact_to_legal_entity` | `adra_legal_entity_dimensions` | many-to-one |

## Named metrics

| Metric | Meaning | SQL | Additivity |
|---|---|---|---|
| `transaction_count` | Number of reconciling items. | `COUNT(*)` | additive |
| `total_amount_abs` | Gross amount of ONE company's items. | `SUM(TRY_CAST(AMOUNT_ABS AS DECIMAL(38,2)))` | semi additive (company) |
| `oldest_item_age_days` | Age in days of the oldest item. | `MAX(TRY_CAST(AGE_DAYS AS INT))` | non additive |

## Notes

- Companies keep different currencies: never add AMOUNT or AMOUNT_ABS across companies.
- Items can belong to a company key with no company record: an inner join to the company table drops them.
