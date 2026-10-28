# Verified checkpoint interruption

On 2026-10-28 session23373 exited1 with PermissionError WinError5 at
checkpoint.tmp.replace(checkpoint.json), worker review finally block.
PID24100 is absent. Last persisted snapshot:707/931 completed,705 valid,
975 cumulative requests and9745225 reserved tokens,0 provider errors.
Read-only receipt reconciliation:529 starting requests +446 new request
receipts =975; no missing response receipts. No quota exhaustion established.
Preserve checkpoint/raw receipts unchanged. Fix transient file replacement
handling with regression tests, then resume a separate v4 edition with all
reservations and source/packet/response validation retained.
