# Deployment health — 2026-09-30

- Daytona sandbox: `75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7`.
- Active release: `/home/daytona/traffic-rag/app/releases/rag-v56-speed-range`.
- `app/current` và `start-api.sh` đều trỏ tới release trên.
- API process: 1 Uvicorn process; health queue báo 2 application workers active.
- Cloudflare Tunnel đang chạy và route `apipl.tuanpq.com` tới `127.0.0.1:8000`.
- Disk: 10 GB tổng, 6,3 GB đã dùng, 3,8 GB trống (63%).
- `/health/ready`: HTTP 200, warmed và ready.
- Log gần nhất: session/ask/request/citation đều 200/202; Antigravity trả 200 và tự refresh access token thành công.

Rollback: giữ release trước trong `/home/daytona/traffic-rag/app/releases`; đổi `app/current`/`start-api.sh` về release trước rồi restart Uvicorn.
