---
name: dim_legal_entities
schema: silver
layer: silver
domain: gl
type: table
status: active
purpose: D365 legal entity master (address and contact details).
grain: one row per legal_entity_id (one legal entity)
primary_key:
- legal_entity_id
entity_column: legal_entity_id
period_columns: []
pii_columns:
- primary_contact_email_description
- primary_contact_email_purpose
- primary_contact_email
- primary_contact_email_is_im
- mdp_created_by
- mdp_modified_by
synonyms: []
built_from: []
known_issues:
- code: empty_column
  note: primary_contact_linkedin_description, primary_contact_phone_purpose, primary_contact_facebook, address_time_zone,
    curp_number all null
proposed_fields:
- grain
- primary_key
reviewed: false
---

# dim_legal_entities

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `legal_entity_id` | string |  |  | `legal_entity_id` |
| `primary_contact_facebook_is_private` | string |  |  | `primary_contact_facebook_is_private` |
| `primary_contact_linkedin_description` | string |  |  | `primary_contact_linkedin_description` |
| `primary_contact_phone_purpose` | string |  |  | `primary_contact_phone_purpose` |
| `primary_contact_facebook` | string |  |  | `primary_contact_facebook` |
| `address_time_zone` | string |  |  | `address_time_zone` |
| `curp_number` | string |  |  | `curp_number` |
| `national_registry_number` | string |  |  | `national_registry_number` |
| `cuc` | string |  |  | `cuc` |
| `external_legal_representative_name` | string |  |  | `external_legal_representative_name` |
| `address_description` | string |  |  | `address_description` |
| `rfc` | string |  |  | `rfc` |
| `address_location_roles` | string |  |  | `address_location_roles` |
| `primary_contact_fax_extension` | string |  |  | `primary_contact_fax_extension` |
| `certified_tax_accountant_name` | string |  |  | `certified_tax_accountant_name` |
| `primary_contact_phone_extension` | string |  |  | `primary_contact_phone_extension` |
| `report_folder` | string |  |  | `report_folder` |
| `legal_form` | string |  |  | `legal_form` |
| `address_longitude` | string |  |  | `address_longitude` |
| `company_name` | string |  |  | `company_name` |
| `person_in_charge` | string |  |  | `person_in_charge` |
| `national_classification_of_company_economic_activity` | string |  |  | `national_classification_of_company_economic_activity` |
| `primary_contact_phone_is_mobile` | string |  |  | `primary_contact_phone_is_mobile` |
| `address_valid_from` | string |  |  | `address_valid_from` |
| `primary_contact_fax_purpose` | string |  |  | `primary_contact_fax_purpose` |
| `primary_contact_telex_description` | string |  |  | `primary_contact_telex_description` |
| `print_corrective_invoice_starting_date` | string |  |  | `print_corrective_invoice_starting_date` |
| `primary_contact_phone_description` | string |  |  | `primary_contact_phone_description` |
| `legal_nature` | string |  |  | `legal_nature` |
| `name_alias` | string |  |  | `name_alias` |
| `trader_number` | string |  |  | `trader_number` |
| `address_country_region_iso_code` | string |  |  | `address_country_region_iso_code` |
| `print_inn_kpp_in_address` | string |  |  | `print_inn_kpp_in_address` |
| `primary_contact_twitter_purpose` | string |  |  | `primary_contact_twitter_purpose` |
| `primary_contact_email_description` | string |  |  | `primary_contact_email_description` |
| `time_zone` | string |  |  | `time_zone` |
| `business_item` | string |  |  | `business_item` |
| `primary_address_location_id` | string |  |  | `primary_address_location_id` |
| `primary_contact_email_purpose` | string |  |  | `primary_contact_email_purpose` |
| `primary_contact_twitter` | string |  |  | `primary_contact_twitter` |
| `primary_contact_telex` | string |  |  | `primary_contact_telex` |
| `initial_capital_investment` | string |  |  | `initial_capital_investment` |
| `primary_contact_facebook_description` | string |  |  | `primary_contact_facebook_description` |
| `party_number` | string |  |  | `party_number` |
| `primary_contact_phone` | string |  |  | `primary_contact_phone` |
| `address_state` | string |  |  | `address_state` |
| `use_for_financial_elimination_process` | string |  |  | `use_for_financial_elimination_process` |
| `curp_legal_representative` | string |  |  | `curp_legal_representative` |
| `legal_representative_name` | string |  |  | `legal_representative_name` |
| `fi_creditor_id` | string |  |  | `fi_creditor_id` |
| `address_city` | string |  |  | `address_city` |
| `address_books` | string |  |  | `address_books` |
| `address_zip_code` | string |  |  | `address_zip_code` |
| `state_inscription` | string |  |  | `state_inscription` |
| `primary_contact_email` | string |  |  | `primary_contact_email` |
| `name` | string |  |  | `name` |
| `primary_contact_linkedin` | string |  |  | `primary_contact_linkedin` |
| `primary_contact_facebook_purpose` | string |  |  | `primary_contact_facebook_purpose` |
| `company_country` | string |  |  | `company_country` |
| `primary_contact_url` | string |  |  | `primary_contact_url` |
| `primary_contact_url_description` | string |  |  | `primary_contact_url_description` |
| `address_latitude` | string |  |  | `address_latitude` |
| `registration_number` | string |  |  | `registration_number` |
| `primary_contact_telex_purpose` | string |  |  | `primary_contact_telex_purpose` |
| `rfc_legal_representative` | string |  |  | `rfc_legal_representative` |
| `primary_contact_email_is_im` | string |  |  | `primary_contact_email_is_im` |
| `print_enterprise_register` | string |  |  | `print_enterprise_register` |
| `company_type` | string |  |  | `company_type` |
| `address_street` | string |  |  | `address_street` |
| `accounting_personnel` | string |  |  | `accounting_personnel` |
| `phonetic_name` | string |  |  | `phonetic_name` |
| `commerce_registration` | string |  |  | `commerce_registration` |
| `full_primary_address` | string |  |  | `full_primary_address` |
| `primary_contact_linkedin_is_private` | string |  |  | `primary_contact_linkedin_is_private` |
| `primary_contact_twitter_is_private` | string |  |  | `primary_contact_twitter_is_private` |
| `company_representative` | string |  |  | `company_representative` |
| `naics` | string |  |  | `naics` |
| `primary_contact_url_purpose` | string |  |  | `primary_contact_url_purpose` |
| `software_identification_code` | string |  |  | `software_identification_code` |
| `address_country_region_id` | string |  |  | `address_country_region_id` |
| `address_district_name` | string |  |  | `address_district_name` |
| `start_date_of_business` | string |  |  | `start_date_of_business` |
| `language_id` | string |  |  | `language_id` |
| `use_for_financial_consolidation_process` | string |  |  | `use_for_financial_consolidation_process` |
| `primary_contact_fax` | string |  |  | `primary_contact_fax` |
| `print_corrective_invoice` | string |  |  | `print_corrective_invoice` |
| `dnb_routing_number` | string |  |  | `dnb_routing_number` |
| `primary_contact_fax_description` | string |  |  | `primary_contact_fax_description` |
| `primary_contact_twitter_description` | string |  |  | `primary_contact_twitter_description` |
| `fiscal_code` | string |  |  | `fiscal_code` |
| `address_county` | string |  |  | `address_county` |
| `accounts_office_reference_number` | string |  |  | `accounts_office_reference_number` |
| `primary_contact_linkedin_purpose` | string |  |  | `primary_contact_linkedin_purpose` |
| `address_valid_to` | string |  |  | `address_valid_to` |
| `localization_country_region_code` | string |  |  | `localization_country_region_code` |
| `vat_on_customer_behalf` | string |  |  | `vat_on_customer_behalf` |
| `vat_num` | string |  |  | `vat_num` |
| `profit_margin_scheme` | string |  |  | `profit_margin_scheme` |
| `vat_refund` | string |  |  | `vat_refund` |
| `import_vat_num` | string |  |  | `import_vat_num` |
| `source_file_name` | string |  |  | `source_file_name` |
| `hash_key` | string |  |  | `hash_key` |
| `mdp_created_by` | string |  |  | `mdp_created_by` |
| `mdp_created_date` | timestamp |  |  | `mdp_created_date` |
| `mdp_modified_by` | string |  |  | `mdp_modified_by` |
| `mdp_modified_date` | timestamp |  |  | `mdp_modified_date` |

## Empty columns

Empty in every row: `primary_contact_linkedin_description`, `primary_contact_phone_purpose`, `primary_contact_facebook`, `address_time_zone`, `curp_number`, `national_registry_number`, `cuc`, `external_legal_representative_name`, `rfc`, `primary_contact_fax_extension`, `certified_tax_accountant_name`, `primary_contact_phone_extension`, `report_folder`, `legal_form`, `company_name`, `person_in_charge`, `national_classification_of_company_economic_activity`, `primary_contact_fax_purpose`, `primary_contact_telex_description`, `primary_contact_phone_description`, `legal_nature`, `trader_number`, `primary_contact_twitter_purpose`, `primary_contact_email_description`, `business_item`, `primary_contact_email_purpose`, `primary_contact_twitter`, `primary_contact_telex`, `primary_contact_facebook_description`, `primary_contact_phone`, `address_state`, `curp_legal_representative`, `legal_representative_name`, `fi_creditor_id`, `address_city`, `address_books`, `address_zip_code`, `state_inscription`, `primary_contact_email`, `primary_contact_linkedin`, `primary_contact_facebook_purpose`, `company_country`, `primary_contact_url`, `primary_contact_url_description`, `registration_number`, `primary_contact_telex_purpose`, `rfc_legal_representative`, `address_street`, `accounting_personnel`, `phonetic_name`, `commerce_registration`, `company_representative`, `naics`, `primary_contact_url_purpose`, `address_district_name`, `language_id`, `primary_contact_fax`, `dnb_routing_number`, `primary_contact_fax_description`, `primary_contact_twitter_description`, `fiscal_code`, `address_county`, `accounts_office_reference_number`, `primary_contact_linkedin_purpose`, `vat_num`, `import_vat_num`. Do not filter or group on them.
