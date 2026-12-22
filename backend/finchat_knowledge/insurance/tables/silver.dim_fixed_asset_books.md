---
name: dim_fixed_asset_books
schema: silver
layer: silver
domain: fa
type: dim
status: active
purpose: 'Fixed asset books of every company: one row per asset per book with status, acquisition price, asset group and
  acquisition date. Use for asset counts, cost and book value across companies, and for asset status.'
grain: one row per asset per book (DATA_AREA_ID, FIXED_ASSET_NUMBER, BOOK_ID)
primary_key:
- DATA_AREA_ID
- FIXED_ASSET_NUMBER
- BOOK_ID
entity_column: DATA_AREA_ID
period_columns: []
pii_columns:
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms:
- assets
- fixed assets
- asset books
- asset book
- portfolio
- invested capital
- acquisition price
- asset status
- asset count
known_issues: []
reviewed: true
proposed_fields: []
---

# dim_fixed_asset_books

Fixed asset books of every company: one row per asset per book with status, acquisition price, asset group and
acquisition date. Use for asset counts, cost and book value across companies, and for asset status.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `DATA_AREA_ID` | string | Company (data area) the asset belongs to. This is the entity column. | company, data area, legal entity | `DATA_AREA_ID` |
| `FIXED_ASSET_NUMBER` | string | Asset number. | asset number, asset id, asset | `FIXED_ASSET_NUMBER` |
| `BOOK_ID` | string | Asset book (e.g. a tax or accounting book). | book | `BOOK_ID` |
| `STATUS` | string | Asset status in the book. | asset status, status | `STATUS` |
| `ACQUISITION_PRICE` | decimal | Acquisition price (cost). | acquisition price, acquisition value, invested capital, cost | `ACQUISITION_PRICE` |
| `FIXED_ASSET_GROUP_ID` | string | Asset group (category). | asset group, asset category, category, group | `FIXED_ASSET_GROUP_ID` |
| `ACQUISITION_DATE` | date | Date the asset was acquired. | acquisition date, acquired | `ACQUISITION_DATE` |
| `MDP_MODIFIED_DATE` | timestamp | Load audit timestamp (not a business date). |  | `MDP_MODIFIED_DATE` |
| `ACQUISITION_METHOD_DESCRIPTION` | string |  |  | `ACQUISITION_METHOD_DESCRIPTION` |
| `ACQUISITION_METHOD_ID` | string |  |  | `ACQUISITION_METHOD_ID` |
| `ACQUISITION_PRICE_REPORTING_CURRENCY` | string |  |  | `ACQUISITION_PRICE_REPORTING_CURRENCY` |
| `ACTUAL_ACQUISITION_DATE` | string |  |  | `ACTUAL_ACQUISITION_DATE` |
| `ALLOW_DEPRECIATION_WHEN_PLACED_IN_SERVICE_AND_DISPOSAL_ARE_IN_THE_SAME_FISCAL_YEAR` | string |  |  | `ALLOW_DEPRECIATION_WHEN_PLACED_IN_SERVICE_AND_DISPOSAL_ARE_IN_THE_SAME_FISCAL_YEAR` |
| `ALLOW_NEGATIVE_NET_BOOK_VALUE` | string |  |  | `ALLOW_NEGATIVE_NET_BOOK_VALUE` |
| `ALLOW_NET_BOOK_VALUE_HIGHER_THAN_ACQUISITION_COSTS` | string |  |  | `ALLOW_NET_BOOK_VALUE_HIGHER_THAN_ACQUISITION_COSTS` |
| `ALTERNATIVE_DEPRECIATION_PROFILE_ID` | string |  |  | `ALTERNATIVE_DEPRECIATION_PROFILE_ID` |
| `ASSET_LEASE_LEASE_BOOK_TYPE` | string |  |  | `ASSET_LEASE_LEASE_BOOK_TYPE` |
| `ASSET_LEASE_LEASE_ID` | string |  |  | `ASSET_LEASE_LEASE_ID` |
| `CALC_ADJ_IN_RB_DEPRECIATIONS` | string |  |  | `CALC_ADJ_IN_RB_DEPRECIATIONS` |
| `CALCULATE_DEPRECIATION` | string |  |  | `CALCULATE_DEPRECIATION` |
| `CONSUMPTION_ESTIMATED` | string |  |  | `CONSUMPTION_ESTIMATED` |
| `CONSUMPTION_FACTOR_ID` | string |  |  | `CONSUMPTION_FACTOR_ID` |
| `CONSUMPTION_UNIT_DEPRECIATION` | string |  |  | `CONSUMPTION_UNIT_DEPRECIATION` |
| `CONSUMPTION_UNIT_DEPRECIATION_REPORTING_CURRENCY` | string |  |  | `CONSUMPTION_UNIT_DEPRECIATION_REPORTING_CURRENCY` |
| `CONSUMPTION_UNIT_ID` | string |  |  | `CONSUMPTION_UNIT_ID` |
| `CREATE_DEPRECIATION_ADJUSTMENTS_WITH_BASIS_ADJUSTMENTS` | string |  |  | `CREATE_DEPRECIATION_ADJUSTMENTS_WITH_BASIS_ADJUSTMENTS` |
| `CUSTOMER_ACCOUNT` | string |  |  | `CUSTOMER_ACCOUNT` |
| `CUSTOMER_INVOICE` | string |  |  | `CUSTOMER_INVOICE` |
| `DEPRECIATION_CONVENTION` | string |  |  | `DEPRECIATION_CONVENTION` |
| `DEPRECIATION_LAST_RUN_DATE` | string |  |  | `DEPRECIATION_LAST_RUN_DATE` |
| `DEPRECIATION_PERIODS` | string | Total depreciation periods of the asset (text: cast to a number). |  | `DEPRECIATION_PERIODS` |
| `DEPRECIATION_PERIODS_REMAINING` | string | Depreciation periods still to run, not years (text). | periods remaining, remaining life | `DEPRECIATION_PERIODS_REMAINING` |
| `DEPRECIATION_PROFILE_ID` | string |  |  | `DEPRECIATION_PROFILE_ID` |
| `DEPRECIATION_RUN_DATE` | string |  |  | `DEPRECIATION_RUN_DATE` |
| `DIMENSION_DISPLAY_VALUE` | string |  |  | `DIMENSION_DISPLAY_VALUE` |
| `DISPOSAL_DATE` | string |  |  | `DISPOSAL_DATE` |
| `EXPECTED_SCRAP_VALUE` | string |  |  | `EXPECTED_SCRAP_VALUE` |
| `EXPECTED_SCRAP_VALUE_REPORTING_CURRENCY` | string |  |  | `EXPECTED_SCRAP_VALUE_REPORTING_CURRENCY` |
| `EXTRAORDINARY_DEPRECIATION_LAST_RUN_DATE` | string |  |  | `EXTRAORDINARY_DEPRECIATION_LAST_RUN_DATE` |
| `EXTRAORDINARY_DEPRECIATION_PROFILE_ID` | string |  |  | `EXTRAORDINARY_DEPRECIATION_PROFILE_ID` |
| `IS_ALLOW_DEPRECIATION_ADJ_SAME_DATE` | string |  |  | `IS_ALLOW_DEPRECIATION_ADJ_SAME_DATE` |
| `IS_MIGRATED_ASSET` | string |  |  | `IS_MIGRATED_ASSET` |
| `IS_POSITIVE_DEPRECIATION` | string |  |  | `IS_POSITIVE_DEPRECIATION` |
| `PLACED_IN_SERVICE` | string |  |  | `PLACED_IN_SERVICE` |
| `POSTING_PROFILE_ID` | string |  |  | `POSTING_PROFILE_ID` |
| `PROVISION_TYPE` | string |  |  | `PROVISION_TYPE` |
| `PURCHASE_ORDER` | string |  |  | `PURCHASE_ORDER` |
| `REPLACEMENT_DATE` | string |  |  | `REPLACEMENT_DATE` |
| `SALES_VALUE` | string |  |  | `SALES_VALUE` |
| `SERVICE_LIFE` | string | Service life in years (text). | useful life, service life | `SERVICE_LIFE` |
| `SORT_FIELD_1_ID` | string |  |  | `SORT_FIELD_1_ID` |
| `SORT_FIELD_2_ID` | string |  |  | `SORT_FIELD_2_ID` |
| `SORT_FIELD_3_ID` | string |  |  | `SORT_FIELD_3_ID` |
| `VENDOR_ACCOUNT` | string |  |  | `VENDOR_ACCOUNT` |
| `VENDOR_INVOICE` | string |  |  | `VENDOR_INVOICE` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |

## Empty columns

Empty in every row: `ACQUISITION_METHOD_DESCRIPTION`, `ACQUISITION_METHOD_ID`, `ALTERNATIVE_DEPRECIATION_PROFILE_ID`, `ASSET_LEASE_LEASE_BOOK_TYPE`, `ASSET_LEASE_LEASE_ID`, `CONSUMPTION_FACTOR_ID`, `CONSUMPTION_UNIT_ID`, `CUSTOMER_ACCOUNT`, `CUSTOMER_INVOICE`, `DIMENSION_DISPLAY_VALUE`, `EXTRAORDINARY_DEPRECIATION_PROFILE_ID`, `PROVISION_TYPE`, `PURCHASE_ORDER`, `SORT_FIELD_1_ID`, `SORT_FIELD_2_ID`, `SORT_FIELD_3_ID`, `VENDOR_ACCOUNT`, `VENDOR_INVOICE`. Do not filter or group on them.

## Joins (approved, use the full key)

| Join | To table | Cardinality |
|---|---|---|
| `asset_book_to_asset` | `dim_fixed_assets` | many-to-one |

Never join on DATA_AREA_ID alone (blocked: every asset would match every asset).

## Notes

- Companies reuse asset numbers: count and join on DATA_AREA_ID and FIXED_ASSET_NUMBER together.
- Book value of open assets: fact_asset_master_transactions.AMOUNT, joined on company and asset number and totalled
  per asset, with the cost taken once.
- "Inactive" assets = STATUS Sold, Scrapped or Closed. "Not financially activated" = STATUS NoAcquisition.
- Column types other than those listed were not profiled yet; confirm with the catalog export (task 08).
