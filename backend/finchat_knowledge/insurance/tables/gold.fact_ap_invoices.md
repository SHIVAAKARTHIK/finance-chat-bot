---
name: fact_ap_invoices
schema: gold
layer: gold
domain: ap
type: view
status: active
purpose: Combines vendor invoices from invoice headers and journals with due dates; status and amounts.
grain: one row per invoice source record
primary_key:
- LEGAL_ENTITY
- INVOICE
- SOURCE_TYPE
entity_column: LEGAL_ENTITY
period_columns:
- INVOICE_DATE
- DUE_DATE
- PAYMENT_DATE
pii_columns: []
synonyms: []
built_from:
- fact_vendor_invoice_headers
- fact_vendor_invoice_lines
- fact_vendor_invoice_journal_headers
- fact_vendor_invoice_journal_lines
- fact_kpmg_vend_payment_bi_vend_trans_open
known_issues: []
proposed_fields: []
reviewed: false
---

# fact_ap_invoices

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `INVOICE` | string | Supplier invoice number; repeats across companies and sources, so count distinct company and invoice. |  | `INVOICE` |
| `SUPPLIER` | string | Supplier name; blank on some rows. |  | `SUPPLIER` |
| `AMOUNT` | string | Invoice amount, zero or positive. Do not net paid against open amounts. |  | `AMOUNT` |
| `JOURNAL_ID` | string | Invoice journal or voucher reference. |  | `JOURNAL_ID` |
| `SOURCE_TYPE` | string | HEADER (unposted invoice headers) or JOURNAL (invoice journals). |  | `SOURCE_TYPE` |
| `STATUS` | string | Where the invoice is; only Ready For Payment is still owed. |  | `STATUS` |
| `INVOICE_DATE` | date | Invoice date. |  | `INVOICE_DATE` |
| `DUE_DATE` | string | Payment due date. |  | `DUE_DATE` |
| `PAYMENT_DATE` | date | Date paid; empty if unpaid. |  | `PAYMENT_DATE` |
| `AGE` | int | Days since the invoice date; very large values come from empty dates, leave them out. |  | `AGE` |
| `CATEGORY` | string |  |  | `CATEGORY` |
| `PO_NUMBER` | string | Purchase order number. |  | `PO_NUMBER` |
| `LEGAL_ENTITY` | string | Company code. |  | `LEGAL_ENTITY` |

## Empty columns

Empty in every row: `PAYMENT_DATE`. Do not filter or group on them.
