# Phase 10 Promotion Runbook

P10.18 is evidence-gated. These commands validate promotion evidence; they do
not change traffic or deployment state.

## Local Gate

Run repository automation and rollback rehearsal:

```powershell
python -m traffic_eval.gates.phase10_production_gate `
  --out-dir data/laws/eval/research/phase10_runtime_promotion/local
```

Run with real Gemini smoke after `config/gemini.keys.env` is filled:

```powershell
python -m traffic_eval.gates.phase10_production_gate `
  --real-gemini-smoke `
  --gemini-env config/gemini.keys.env `
  --out-dir data/laws/eval/research/phase10_runtime_promotion/real_smoke
```

## Deployment Evidence

After Daytona, Cloudflare, metrics, alerts, and rollback smoke are live, copy
`deployment-evidence.example.json`, fill the real values, and pass it to the
gate:

```powershell
python -m traffic_eval.gates.phase10_production_gate `
  --deployment-evidence deploy/promotion/deployment-evidence.json `
  --out-dir data/laws/eval/research/phase10_runtime_promotion/live
```

Add `--owner-approved` only after the owner explicitly approves the 100% step.

## Closeout Evidence

After 1%, 5%, 10%, 25%, 50%, owner-approved 100%, and stabilization all pass,
copy `closeout-evidence.example.json`, fill the real values, and validate:

```powershell
python -m tools.ops.phase10_validate_closeout `
  --evidence deploy/promotion/closeout-evidence.json `
  --expected-config-fingerprint <64-char-fingerprint> `
  --out data/laws/eval/research/phase10_runtime_promotion/live/phase10-closeout.json
```

The validator rejects raw query/prompt/provider fields and obvious secret
patterns.
