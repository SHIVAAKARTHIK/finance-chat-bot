---
name: portal_users_log
schema: gold
layer: gold
domain: null
type: table
status: active
purpose: Audits Digital Finance Portal sign-in events from Entra ID.
grain: one row per signin_id (one sign-in event)
primary_key:
- signin_id
entity_column: null
period_columns:
- signin_timestamp
pii_columns:
- user_principal_name
- user_display_name
synonyms: []
built_from: []
known_issues: []
proposed_fields:
- grain
- primary_key
reviewed: false
---

# portal_users_log

Digital Finance Portal user sign-in audit log (sourced from Entra ID via Log Analytics). Currently populated with sample data.

## Columns

| Column | Type | Meaning | Also called | SQL expression |
|---|---|---|---|---|
| `signin_id` | string | Unique Entra sign-in event ID |  | `signin_id` |
| `signin_timestamp` | timestamp | Sign-in event time (UTC) |  | `signin_timestamp` |
| `user_principal_name` | string | User UPN |  | `user_principal_name` |
| `user_display_name` | string | User display name |  | `user_display_name` |
| `user_type` | string | Member or Guest |  | `user_type` |
| `app_display_name` | string | Application signed into |  | `app_display_name` |
| `client_app_used` | string | Client app type (Browser, Mobile Apps and Desktop clients) |  | `client_app_used` |
| `ip_address` | string | Source IP address |  | `ip_address` |
| `country` | string | Country/region code (ISO 3166-1 alpha-2) |  | `country` |
| `state` | string | State / province |  | `state` |
| `city` | string | City |  | `city` |
| `operating_system` | string | Device operating system |  | `operating_system` |
| `browser` | string | Browser and version |  | `browser` |
| `device_id` | string | Entra device ID (null for unregistered devices) |  | `device_id` |
| `is_compliant` | boolean | Device compliant per Intune |  | `is_compliant` |
| `is_managed` | boolean | Device managed |  | `is_managed` |
| `authentication_requirement` | string | singleFactorAuthentication / multiFactorAuthentication |  | `authentication_requirement` |
| `authentication_methods` | string | Authentication methods used, comma separated |  | `authentication_methods` |
| `conditional_access_status` | string | success / failure / notApplied |  | `conditional_access_status` |
| `risk_level` | string | Aggregated risk level: none / low / medium / high |  | `risk_level` |
| `risk_state` | string | none / atRisk / remediated / dismissed |  | `risk_state` |
| `result_code` | int | Entra result code (0 = success) |  | `result_code` |
| `result_reason` | string | Result / failure reason |  | `result_reason` |
| `session_id` | string | Session correlation ID |  | `session_id` |
| `tenant_id` | string | Entra tenant ID |  | `tenant_id` |
