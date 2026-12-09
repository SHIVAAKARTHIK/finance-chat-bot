---
name: fact_vend_invoice_jour_bi_entities
schema: silver
layer: silver
domain: ap
type: table
status: active
purpose: Vendor invoice journal table extract.
grain: one row per SOURCE_KEY (one vendor invoice journal entry)
primary_key:
- SOURCE_KEY
entity_column: DATA_AREA_ID
period_columns: []
pii_columns:
- SYS_CREATED_BY
- VENDOR_REQUESTED_WORKER_EMAIL
- MDP_CREATED_BY
- MDP_MODIFIED_BY
synonyms: []
built_from: []
known_issues:
- code: empty_column
  note: TAX_SETOFF_VOUCHER_IN, CONSIGNOR_ACCOUNT_RU, INTER_COMPANY_SALES_ID all null
proposed_fields:
- grain
- primary_key
reviewed: false
---

# fact_vend_invoice_jour_bi_entities

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `DATA_AREA_ID` | string |  |  | `DATA_AREA_ID` |
| `SOURCE_KEY` | string |  |  | `SOURCE_KEY` |
| `TAX_SETOFF_VOUCHER_IN` | string |  |  | `TAX_SETOFF_VOUCHER_IN` |
| `UNITED_VAT_INVOICE_LT` | string |  |  | `UNITED_VAT_INVOICE_LT` |
| `CONSIGNOR_ACCOUNT_RU` | string |  |  | `CONSIGNOR_ACCOUNT_RU` |
| `INTER_COMPANY_SALES_ID` | string |  |  | `INTER_COMPANY_SALES_ID` |
| `DOCUMENT_ORIGIN` | string |  |  | `DOCUMENT_ORIGIN` |
| `PAYMENT_DAY_ID` | string |  |  | `PAYMENT_DAY_ID` |
| `NUMBER_SEQUENCE_GROUP` | string |  |  | `NUMBER_SEQUENCE_GROUP` |
| `INVOICE_ACCOUNT` | string |  |  | `INVOICE_ACCOUNT` |
| `ATTORNEY_DATE_RU` | string |  |  | `ATTORNEY_DATE_RU` |
| `RETURN_ITEM_NUM` | string |  |  | `RETURN_ITEM_NUM` |
| `INVOICE_AMOUNT_MST` | string |  |  | `INVOICE_AMOUNT_MST` |
| `FISCAL_DOCUMENT_TYPE_BR` | string |  |  | `FISCAL_DOCUMENT_TYPE_BR` |
| `POSTING_PROFILE` | string |  |  | `POSTING_PROFILE` |
| `PLAFOND_DATE_IT` | string |  |  | `PLAFOND_DATE_IT` |
| `LIST_CODE` | string |  |  | `LIST_CODE` |
| `DOCUMENT_NUM` | string |  |  | `DOCUMENT_NUM` |
| `SYS_REC_VERSION` | string |  |  | `SYS_REC_VERSION` |
| `PARTY_TAX_ID` | string |  |  | `PARTY_TAX_ID` |
| `TAX_ROUND_OFF` | string |  |  | `TAX_ROUND_OFF` |
| `VENDOR_GROUP` | string |  |  | `VENDOR_GROUP` |
| `PAYMENT_ID` | string |  |  | `PAYMENT_ID` |
| `TAX_INVOICE_PURCHASE_ID` | string |  |  | `TAX_INVOICE_PURCHASE_ID` |
| `ITEM_BUYER_GROUP_ID` | string |  |  | `ITEM_BUYER_GROUP_ID` |
| `VAT_NUM` | string |  |  | `VAT_NUM` |
| `VENDOR_CONSIGNMENT_INVOICE_JP` | string |  |  | `VENDOR_CONSIGNMENT_INVOICE_JP` |
| `TAX_PRINT_ON_INVOICE` | string |  |  | `TAX_PRINT_ON_INVOICE` |
| `INTER_COMPANY_LEDGER_VOUCHER` | string |  |  | `INTER_COMPANY_LEDGER_VOUCHER` |
| `CONSIGNEE_ACCOUNT_RU` | string |  |  | `CONSIGNEE_ACCOUNT_RU` |
| `CORRECTED_INVOICE_ID_RU` | string |  |  | `CORRECTED_INVOICE_ID_RU` |
| `EXCHANGE_RATE` | string |  |  | `EXCHANGE_RATE` |
| `FACTURED_FULLY_RU` | string |  |  | `FACTURED_FULLY_RU` |
| `LOGISTICS_ELECTRONIC_ADDRESS` | string |  |  | `LOGISTICS_ELECTRONIC_ADDRESS` |
| `CONTRACT_NUM_SA` | string |  |  | `CONTRACT_NUM_SA` |
| `DESCRIPTION` | string |  |  | `DESCRIPTION` |
| `INVENT_PROFILE_TYPE_RU` | string |  |  | `INVENT_PROFILE_TYPE_RU` |
| `DELIVERY_ADDRESS_LT` | string |  |  | `DELIVERY_ADDRESS_LT` |
| `SYS_MODIFIED_DATE_TIME` | string |  |  | `SYS_MODIFIED_DATE_TIME` |
| `SOURCE_DOCUMENT_HEADER` | string |  |  | `SOURCE_DOCUMENT_HEADER` |
| `CREATED_ON` | string |  |  | `CREATED_ON` |
| `VENDOR_PAYMENT_GROUP` | string |  |  | `VENDOR_PAYMENT_GROUP` |
| `INVOICE_AMOUNT` | string |  |  | `INVOICE_AMOUNT` |
| `PREPAYMENT` | string |  |  | `PREPAYMENT` |
| `OFFSESSION_ID_RU` | string |  |  | `OFFSESSION_ID_RU` |
| `ORDER_ACCOUNT` | string |  |  | `ORDER_ACCOUNT` |
| `DELIVERY_TERM` | string |  |  | `DELIVERY_TERM` |
| `SALES_PURCH_OPERATION_TYPE_BR` | string |  |  | `SALES_PURCH_OPERATION_TYPE_BR` |
| `PROFORMA` | string |  |  | `PROFORMA` |
| `SYS_DATA_AREA_ID` | string |  |  | `SYS_DATA_AREA_ID` |
| `INTER_COMPANY_POSTED` | string |  |  | `INTER_COMPANY_POSTED` |
| `SUM_LINE_DISCOUNT` | string |  |  | `SUM_LINE_DISCOUNT` |
| `LANGUAGE_ID` | string |  |  | `LANGUAGE_ID` |
| `SERVICE_CODE_ON_DLV_ADDRESS_BR` | string |  |  | `SERVICE_CODE_ON_DLV_ADDRESS_BR` |
| `REPORTING_CURRENCY_EXCHANGE_RATE` | string |  |  | `REPORTING_CURRENCY_EXCHANGE_RATE` |
| `VEND_INVOICE_DECLARATION_IS` | string |  |  | `VEND_INVOICE_DECLARATION_IS` |
| `INVENT_BAILEE_RECEIPT_REPORT_ID_RU` | string |  |  | `INVENT_BAILEE_RECEIPT_REPORT_ID_RU` |
| `BANK_LC_IMPORT_LINE` | string |  |  | `BANK_LC_IMPORT_LINE` |
| `TAX_SPECIFY_BY_LINE` | string |  |  | `TAX_SPECIFY_BY_LINE` |
| `VENDOR_VAT_DATE` | string |  |  | `VENDOR_VAT_DATE` |
| `INVOICE_DATE` | string |  |  | `INVOICE_DATE` |
| `RECEIVED_DATE` | string |  |  | `RECEIVED_DATE` |
| `EXCHANGE_RATE_SECONDARY` | string |  |  | `EXCHANGE_RATE_SECONDARY` |
| `INCL_TAX` | string |  |  | `INCL_TAX` |
| `TAX_ID` | string |  |  | `TAX_ID` |
| `VEND_FINAL_USER_BR` | string |  |  | `VEND_FINAL_USER_BR` |
| `IMPORTED_SALES_TAX` | string |  |  | `IMPORTED_SALES_TAX` |
| `CURRENCY_CODE` | string |  |  | `CURRENCY_CODE` |
| `INVOICE_TYPE` | string |  |  | `INVOICE_TYPE` |
| `SUM_MARKUP` | string |  |  | `SUM_MARKUP` |
| `PURCHASE_ID` | string |  |  | `PURCHASE_ID` |
| `IMPORTED_AMOUNT` | string |  |  | `IMPORTED_AMOUNT` |
| `SUM_MARKUP_MST` | string |  |  | `SUM_MARKUP_MST` |
| `TRIANGULATION` | string |  |  | `TRIANGULATION` |
| `CASH_DISCOUNT` | string |  |  | `CASH_DISCOUNT` |
| `TAX_GROUP` | string |  |  | `TAX_GROUP` |
| `QUANTITY` | string |  |  | `QUANTITY` |
| `INTRASTAT_ADD_VALUE_LV` | string |  |  | `INTRASTAT_ADD_VALUE_LV` |
| `INVOICE_ID` | string |  |  | `INVOICE_ID` |
| `DUE_DATE` | string |  |  | `DUE_DATE` |
| `SYS_CREATED_BY` | string |  |  | `SYS_CREATED_BY` |
| `CASH_DISCOUNT_DATE` | string |  |  | `CASH_DISCOUNT_DATE` |
| `CASH_DISCOUNT_PERCENT` | string |  |  | `CASH_DISCOUNT_PERCENT` |
| `VENDOR_REQUESTED_WORKER_EMAIL` | string |  |  | `VENDOR_REQUESTED_WORKER_EMAIL` |
| `ATTORNEY_ID_RU` | string |  |  | `ATTORNEY_ID_RU` |
| `REMITTANCE_ADDRESS` | string |  |  | `REMITTANCE_ADDRESS` |
| `WEIGHT` | string |  |  | `WEIGHT` |
| `DELIVERY_MODE` | string |  |  | `DELIVERY_MODE` |
| `VENDOR_INVOICE_GROUP` | string |  |  | `VENDOR_INVOICE_GROUP` |
| `FIXED_DUE_DATE` | string |  |  | `FIXED_DUE_DATE` |
| `INVOICE_ROUND_OFF` | string |  |  | `INVOICE_ROUND_OFF` |
| `VOLUME` | string |  |  | `VOLUME` |
| `DELIVERY_NAME` | string |  |  | `DELIVERY_NAME` |
| `END_DISC_MST` | string |  |  | `END_DISC_MST` |
| `INTRASTAT_FULFILLMENT_DATE_HU` | string |  |  | `INTRASTAT_FULFILLMENT_DATE_HU` |
| `DELIVERY_POSTAL_ADDRESS` | string |  |  | `DELIVERY_POSTAL_ADDRESS` |
| `REVERSE_CHARGE_AMOUNT` | string |  |  | `REVERSE_CHARGE_AMOUNT` |
| `INVOICE_SERIES_MX` | string |  |  | `INVOICE_SERIES_MX` |
| `CORRECTED_INVOICE_DATE_RU` | string |  |  | `CORRECTED_INVOICE_DATE_RU` |
| `INTRASTAT_DISPATCH` | string |  |  | `INTRASTAT_DISPATCH` |
| `ENTERPRISE_NUMBER` | string |  |  | `ENTERPRISE_NUMBER` |
| `COUNTRY_REGION_ID` | string |  |  | `COUNTRY_REGION_ID` |
| `INTER_COMPANY_COMPANY_ID` | string |  |  | `INTER_COMPANY_COMPANY_ID` |
| `CORRECT_RU` | string |  |  | `CORRECT_RU` |
| `CORRECTION_TYPE_RU` | string |  |  | `CORRECTION_TYPE_RU` |
| `VAT_AMOUNT_IN` | string |  |  | `VAT_AMOUNT_IN` |
| `REASON_TABLE_REF_BR` | string |  |  | `REASON_TABLE_REF_BR` |
| `OPERATION_TYPE_MX` | string |  |  | `OPERATION_TYPE_MX` |
| `CFDI_UUID_MX` | string |  |  | `CFDI_UUID_MX` |
| `VAT_ON_PAYMENT_RU` | string |  |  | `VAT_ON_PAYMENT_RU` |
| `ATTORNEY_ISSUED_NAME_RU` | string |  |  | `ATTORNEY_ISSUED_NAME_RU` |
| `LEDGER_VOUCHER` | string |  |  | `LEDGER_VOUCHER` |
| `PAYMENT_SCHEDULE` | string |  |  | `PAYMENT_SCHEDULE` |
| `INTERNAL_INVOICE_ID` | string |  |  | `INTERNAL_INVOICE_ID` |
| `INTENT_LETTER_ID_IT` | string |  |  | `INTENT_LETTER_ID_IT` |
| `STATE_INVOICE_PRINTED_LV` | string |  |  | `STATE_INVOICE_PRINTED_LV` |
| `DLV_ADDRESS_LV` | string |  |  | `DLV_ADDRESS_LV` |
| `NUMBER_SEQUENCE_CODE_LT` | string |  |  | `NUMBER_SEQUENCE_CODE_LT` |
| `COST_LEDGER_VOUCHER` | string |  |  | `COST_LEDGER_VOUCHER` |
| `TAX_WITHHOLD_AMOUNT_IN` | string |  |  | `TAX_WITHHOLD_AMOUNT_IN` |
| `SOURCE_DOCUMENT_LINE` | string |  |  | `SOURCE_DOCUMENT_LINE` |
| `PARM_ID` | string |  |  | `PARM_ID` |
| `NON_REAL_REVENUE_RU` | string |  |  | `NON_REAL_REVENUE_RU` |
| `EU_SALES_LIST` | string |  |  | `EU_SALES_LIST` |
| `DOCUMENT_DATE` | string |  |  | `DOCUMENT_DATE` |
| `WHO_IS_AUTHOR_LT` | string |  |  | `WHO_IS_AUTHOR_LT` |
| `PURCHASE_TYPE` | string |  |  | `PURCHASE_TYPE` |
| `PAYMENT` | string |  |  | `PAYMENT` |
| `PURCHASE_AGREEMENT_HEADER_PSN` | string |  |  | `PURCHASE_AGREEMENT_HEADER_PSN` |
| `CASH_DISCOUNT_CODE` | string |  |  | `CASH_DISCOUNT_CODE` |
| `DELIVERY_NAME_LT` | string |  |  | `DELIVERY_NAME_LT` |
| `DELIVERY_DATE_ES` | string |  |  | `DELIVERY_DATE_ES` |
| `SALES_BALANCE` | string |  |  | `SALES_BALANCE` |
| `END_DISC` | string |  |  | `END_DISC` |
| `STATE` | string |  |  | `STATE` |
| `PURCHASE_RECEIPT_DATE_W` | string |  |  | `PURCHASE_RECEIPT_DATE_W` |
| `CONS_TARGET_JP` | string |  |  | `CONS_TARGET_JP` |
| `TRANSPORTATION_DOCUMENT` | string |  |  | `TRANSPORTATION_DOCUMENT` |
| `SUM_TAX` | string |  |  | `SUM_TAX` |
| `SOURCE_FILE_NAME` | string |  |  | `SOURCE_FILE_NAME` |
| `HASH_KEY` | string |  |  | `HASH_KEY` |
| `MDP_CREATED_BY` | string |  |  | `MDP_CREATED_BY` |
| `MDP_CREATED_DATE` | timestamp |  |  | `MDP_CREATED_DATE` |
| `MDP_MODIFIED_BY` | string |  |  | `MDP_MODIFIED_BY` |
| `MDP_MODIFIED_DATE` | timestamp |  |  | `MDP_MODIFIED_DATE` |

## Empty columns

Empty in every row: `TAX_SETOFF_VOUCHER_IN`, `CONSIGNOR_ACCOUNT_RU`, `INTER_COMPANY_SALES_ID`, `PAYMENT_DAY_ID`, `NUMBER_SEQUENCE_GROUP`, `RETURN_ITEM_NUM`, `DOCUMENT_NUM`, `PAYMENT_ID`, `TAX_INVOICE_PURCHASE_ID`, `ITEM_BUYER_GROUP_ID`, `VAT_NUM`, `INTER_COMPANY_LEDGER_VOUCHER`, `CONSIGNEE_ACCOUNT_RU`, `CORRECTED_INVOICE_ID_RU`, `CONTRACT_NUM_SA`, `DESCRIPTION`, `DELIVERY_ADDRESS_LT`, `VENDOR_PAYMENT_GROUP`, `OFFSESSION_ID_RU`, `DELIVERY_TERM`, `INVENT_BAILEE_RECEIPT_REPORT_ID_RU`, `TAX_GROUP`, `VENDOR_REQUESTED_WORKER_EMAIL`, `ATTORNEY_ID_RU`, `DELIVERY_MODE`, `VENDOR_INVOICE_GROUP`, `INVOICE_SERIES_MX`, `INTRASTAT_DISPATCH`, `ENTERPRISE_NUMBER`, `INTER_COMPANY_COMPANY_ID`, `CFDI_UUID_MX`, `ATTORNEY_ISSUED_NAME_RU`, `PAYMENT_SCHEDULE`, `INTENT_LETTER_ID_IT`, `DLV_ADDRESS_LV`, `NUMBER_SEQUENCE_CODE_LT`, `EU_SALES_LIST`, `CASH_DISCOUNT_CODE`, `DELIVERY_NAME_LT`, `STATE`. Do not filter or group on them.
