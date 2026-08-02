# RF14.6 Credential Rotation Runbook

Never record a credential value, prefix, provider payload, or decrypted message in this runbook or any RF14.6 artifact. Record only `sha256:` fingerprint hashes after the owner performs the provider-side action.

| Family | Rotate at | Verify new / old rejected | Affected variables | Owner action / rollback |
| --- | --- | --- | --- | --- |
| supabase_service_role | Supabase project API settings | staging health succeeds; prior key rejected | `TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY` | Owner rotates/revokes; restore only a newly-issued emergency key |
| supabase_anon_or_publishable | Supabase project API settings | approved staging request succeeds; prior key rejected | Supabase anon/publishable variables | Owner action; reissue instead of reusing old key |
| supabase_jwt_secret_if_used | Supabase JWT settings | new signed session succeeds; old signature rejected | Supabase JWT variables | Owner action; invalidate old sessions as planned |
| supabase_db_password | Supabase database settings | staging DB connection succeeds; old password rejected | `SUPABASE_DB_PASSWORD`, DB URL | Owner action; use provider recovery runbook |
| gemini_google_api_key | Google AI Studio/Cloud sandbox | approved sandbox request succeeds; old key rejected | `GEMINI_API_KEY`, `GOOGLE_API_KEY` | Owner action; keep production billing out of scope |
| telegram_bot_token | BotFather | sandbox bot health succeeds; old token rejected | `TELEGRAM_BOT_TOKEN` | Owner action; update approved sandbox only |
| r2_access_key_id / r2_secret_access_key | Cloudflare R2 | scoped staging object operation succeeds; old credential rejected | R2/AWS variables | Owner action; revoke pair together |
| jwt_secret / encryption_key | approved secret manager | new session/decryption test succeeds; prior material rejected | session/encryption variables | Owner action; follow data/key-version migration plan |
| provider_api_keys | respective provider sandbox | sandbox probe succeeds; old key rejected | provider key variables | Owner action; revoke at provider |

Rollback never restores a revoked credential. Roll back configuration to a newly-issued, verified replacement and document only its fingerprint hash.
