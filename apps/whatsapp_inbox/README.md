# Optiblack WhatsApp Inbox

Unified WhatsApp conversations for Frappe CRM Leads and Deals, backed directly by the Meta WhatsApp Cloud API.

## Features

- Canonical E.164 phone storage and duplicate-safe conversation lookup
- Deal-first automatic CRM matching with Lead fallback
- Automatic Deal creation for every unmatched incoming phone number
- Unified incoming and outgoing message history
- Unread, open, closed, search, and CRM context states
- Manual Lead/Deal linking and explicit Lead/Deal creation
- CRM Lead and Deal actions that open the matching conversation
- Responsive single-pane mobile inbox
- Safe Meta configuration health and actionable send errors
- Optional Meta webhook signature verification

## Site configuration

Set the required values without committing credentials to source control:

```bash
bench --site your-site set-config wa_access_token 'META_ACCESS_TOKEN'
bench --site your-site set-config wa_phone_number_id 'META_PHONE_NUMBER_ID'
bench --site your-site set-config wa_verify_token 'YOUR_WEBHOOK_VERIFY_TOKEN'
```

Recommended production values:

```bash
bench --site your-site set-config wa_app_secret 'META_APP_SECRET'
bench --site your-site set-config wa_graph_api_version 'v26.0'
bench --site your-site set-config wa_default_country_code '91'
bench --site your-site set-config wa_default_deal_owner 'Administrator'
```

`wa_app_secret` enables verification of Meta's `X-Hub-Signature-256` header. `wa_webhook_secret` is accepted as a backwards-compatible alias.

Automatic Deal creation is enabled by default. Set `wa_auto_create_deals` to `0` to disable it. Incoming numbers that already match a Deal are linked to that Deal; numbers that match only a Lead are linked to that Lead and do not create duplicates.

## Meta webhook

Configure Meta to call:

```text
https://your-domain/api/method/whatsapp_inbox.api.webhook.receive_message
```

Use the same verification token stored in `wa_verify_token` and subscribe to WhatsApp message events.

## Install and update

```bash
bench --site your-site install-app whatsapp_inbox
bench --site your-site migrate
bench build --app whatsapp_inbox
bench --site your-site clear-cache
```

The app creates the CRM Lead and Deal form actions during installation and after migrations.

## Diagnostics

Open `/app/wa-inbox`. The connection banner verifies the configured token and Phone Number ID without exposing either value. Authentication error code `190` means the Meta access token must be replaced.

Run the regression suite on a development site:

```bash
bench --site your-site set-config allow_tests true
bench --site your-site run-tests --app whatsapp_inbox
bench --site your-site set-config allow_tests false
```

## License

MIT
