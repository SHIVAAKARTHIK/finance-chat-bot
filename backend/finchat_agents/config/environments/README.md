# Per-instance settings

`APP_ENV` (dev, qa, demo or prod; default dev) picks `<APP_ENV>.yaml`. `base.yaml` is read first, the instance file after it.
Real environment variables always win over both. Only the `*.example.yaml` files are committed.

| What | Where |
|---|---|
| Hostnames, catalog, model IDs, switches, limits | `base.yaml` / `<env>.yaml` |
| `AZURE_CLIENT_SECRET`, `ANTHROPIC_API_KEY`, AWS keys | environment variables. On Azure App Service, Key Vault references |

## Azure App Service, per instance

1. One App Service app and one Key Vault per instance (e.g. `kv-finchat-prod`), same secret names in every vault.
2. Turn on the app's system-assigned Managed Identity. In the vault give it the role **Key Vault Secrets User**.
3. App settings: `APP_ENV=prod`, and one setting per secret whose value is a reference, version left out:
   `AZURE_CLIENT_SECRET = @Microsoft.KeyVault(VaultName=kv-finchat-prod;SecretName=azure-client-secret)`
4. In the portal check each reference shows as resolved. If the vault has a firewall, add VNet integration.
5. Prod switch-on: deploy the real `prod.yaml` with the app (or set its values as app settings).

Local development keeps using `backend/.env`.
