# BE live readiness blockers — 2026-06-30

Status: local BE implementation/readiness work can continue; live promotion is
blocked by owner-operated production inputs and Daytona/Supabase tooling.

This note records the items that are intentionally not available in the local
workspace, so they do not get lost while work moves to the next local task.

## Current local state

- Latest FE contract/docs commit: `41222a5 Update frontend requirements for BE contracts`.
- Latest BE-13 live/R2 readiness commit: `1fc94f8 Prepare BE-13 live R2 drill`.
- BE-13 local/fake R2 readiness is implemented and covered by production tests.
- Phase 10 local gate was rerun after BE-13 readiness:
  - artifact directory:
    `data/laws/eval/research/phase10_runtime_promotion/local_be_live_blockers_followup/`
  - decision: `phase10_blocked_environment_required`
  - config fingerprint:
    `f4eeacd562747d2dbbce8b0f02406e0a45101405e9d39e37d734f18aec7169c2`
  - local shadow SLO: `pass`
  - rollback rehearsal: `pass`
  - production/default changed: `false`

## Missing locally / owner-operated

The local workstation did not have:

- `C:\PROJECT\GP\secrets\production.env`
- `C:\PROJECT\GP\production.env`
- `C:\PROJECT\GP\deploy\daytona\production.env`
- `C:\PROJECT\GP\config\production.daytona.env`
- `supabase`
- `pg_dump`
- `psql`

The following values/tools must be present on Daytona or another approved live
operations host before live drills/promotion:

- Supabase project credentials and DB password/JWT smoke inputs.
- `TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY` as base64 for exactly 32 random bytes.
- Private R2 bucket credentials for `traffic-rag-private`.
- Supabase CLI and PostgreSQL client tooling for managed dumps/migrations.
- Cloudflare Access/Turnstile live configuration and JWT/JWKS validation.
- Live API/public/ops hostnames through Cloudflare tunnel.
- Metrics, alerting, and dead-man evidence.
- Owner approval for 100% runtime promotion.

## Live tasks still pending

1. Apply live Supabase migrations after credentials/tooling are available:
   - BE-11 history/auth migration.
   - BE-12A analytics/feedback migration.
   - BE-14 memory migration.
   - BE-15 clarification-state migration if not already included in the live
     migration chain.
2. Run BE-13D live backup/restore drill:
   - `deploy/backup/supabase-backup.sh`
   - `deploy/backup/supabase-restore-drill.sh`
   - `python -m tools.ops.backup_health_check --env-file /home/daytona/traffic-rag/secrets/production.env`
   - enable `TRAFFIC_RAG_BACKUP_ENABLED=true` only after backup and restore
     health are fresh.
3. Run authenticated production smoke:
   - BE-11 cross-device history ownership.
   - BE-12A usage/feedback analytics ownership.
   - BE-13 backup health and restore evidence.
   - BE-14 server-built memory/context validation.
   - BE-15 clarification flow before RAG.
4. Fill and validate Phase 10 live deployment evidence:
   - `deploy/promotion/deployment-evidence.json`
   - `deploy/promotion/closeout-evidence.json`
   - run `traffic_eval.gates.phase10_production_gate` with deployment evidence.
   - run `tools.ops.phase10_validate_closeout` after 1/5/10/25/50/100 and
     stabilization pass.

## Next safe local work

Until the live inputs above exist, continue only local-safe work:

- keep FE requirements aligned with BE contracts;
- harden docs/runbooks and evidence templates;
- run local production suites after each BE change;
- do not claim `phase10_runtime_promoted` from mock/local evidence.
