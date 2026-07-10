# RF13.2 Rollback Commands

```powershell
$env:TRAFFIC_RAG_KILL_SWITCH="true"
$env:TRAFFIC_RAG_RF13_ENABLED="false"
$env:TRAFFIC_RAG_CANARY_PERCENT="0"
$env:TRAFFIC_RAG_ROLLBACK_ROUTE="bm25_safe_router"
```

Verify candidate disabled, RF11 candidate guard disabled or shadow-only, and safe route active.
