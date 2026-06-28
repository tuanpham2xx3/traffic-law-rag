# Cloudflare Dead-Man Monitor

This folder contains the P10.15 external uptime monitor template. It is intended
for a scheduled Cloudflare Worker that checks the public API health endpoint and
sends outbound-only Telegram alerts when the API/tunnel is unavailable or
recovers.

Required Worker secrets:

```text
TELEGRAM_BOT_TOKEN
TELEGRAM_ALERT_CHAT_ID
```

Required Worker variables:

```text
HEALTH_URL=https://apihoidapgiaothong.pqt69.site/health/live
ENVIRONMENT=production
RELEASE_ID=<current-release-id>
```

Required KV binding:

```text
DEADMAN_STATE
```

The Worker must not expose operations controls, deployment controls, shell
commands, rollback actions, or any production secret.
