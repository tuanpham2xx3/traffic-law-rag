# Kế hoạch deploy Backend local theo mô hình production-like

Ngày lập: 2026-07-03  
Phạm vi: Backend Traffic-RAG trên máy Windows hiện tại  
Trạng thái: `planned / not_deployed`  
Mục tiêu gần nhất: dựng một môi trường local có hành vi vận hành gần production
nhất trước khi deploy VPS.

## 1. Quyết định kiến trúc

Chạy backend trong **Ubuntu WSL2**, theo đúng contract hiện có:

- direct Python, không dùng Docker ở vòng đầu;
- Python virtualenv riêng;
- Supervisor quản lý Uvicorn và `cloudflared`;
- Uvicorn chỉ bind `127.0.0.1:8000`;
- đúng 1 Uvicorn worker;
- TLS/hostname/Access đi qua Cloudflare Tunnel ở vòng kiểm thử edge;
- app release, corpus, state, secrets và log nằm tách riêng;
- giữ đồng thời release hiện tại và release trước để rollback.

Không chọn PowerShell-native vì production automation hiện dùng Bash, Linux
permissions, symlink, Supervisor và Unix signal. Không chọn Docker vì
`ProductionConfig.validate()` hiện khóa:

```text
TRAFFIC_RAG_DEPLOYMENT_RUNTIME=direct_python
TRAFFIC_RAG_PROCESS_SUPERVISOR=supervisor_daytona_entrypoint
TRAFFIC_RAG_BIND_HOST=127.0.0.1
TRAFFIC_RAG_BIND_PORT=8000
TRAFFIC_RAG_UVICORN_WORKERS=1
TRAFFIC_RAG_CLOUDFLARED_PROTOCOL=http2
```

Máy hiện tại đã có:

- Windows + WSL2;
- distro mặc định Ubuntu, đang chạy;
- Python Windows 3.12.10;
- `cloudflared` Windows 2025.11.1;
- corpus local có manifest tại
  `data/laws/runtime/corpus/current/corpus-manifest.json`;
- chunks hiện có tại `data/laws/chunks/corpus_v1_chunks.jsonl`.

Python, Supervisor và `cloudflared` vẫn phải được kiểm tra/cài riêng **bên trong
WSL2**. Không lấy sự tồn tại của binary Windows làm bằng chứng cho runtime WSL.

## 2. Mức độ production-like

Kế hoạch chia thành hai mức để không đánh đồng local smoke với production:

### Mức L1 — origin rehearsal

Chạy toàn bộ process, config production, corpus, SQLite, Supervisor, restart,
log rotation và rollback trong WSL2. Chỉ kiểm tra origin qua loopback và Host
header.

L1 chưa chứng minh:

- HTTPS và Secure cookie trên browser;
- Cloudflare WAF/Tunnel;
- Turnstile hostname;
- Cloudflare Access;
- CORS/CSRF từ frontend HTTPS thật;
- external dead-man monitoring.

### Mức L2 — edge rehearsal

Dùng ba **staging hostname** riêng qua Cloudflare Tunnel:

```text
public: local-hoidapgiaothong.<domain>
api:    local-apihoidapgiaothong.<domain>
ops:    local-opshoidapgiaothong.<domain>
```

L2 dùng credential sandbox/staging thật cho Turnstile, Cloudflare Access,
Supabase, Gemini, R2 và Telegram. Không dùng wildcard origin, không tắt
CORS/CSRF/Turnstile để “cho test chạy”.

Chỉ L2 qua đủ gate mới được ghi nhận là `local_production_like_ready`.

## 3. Layout mục tiêu trong WSL2

Giữ layout tương đương Daytona để tái sử dụng script:

```text
/home/daytona/traffic-rag/
  app/
    releases/<release-id>/
    current -> releases/<release-id>
    previous -> releases/<previous-id>
  corpus/
    releases/<corpus-release-id>/
    current -> releases/<corpus-release-id>
  venv/
  secrets/production.env
  state/runtime.sqlite3
  state/backup-health.json
  logs/
  supervisor/
  tmp/
```

Active tree phải nằm trong filesystem Linux của WSL, không đặt dưới `/mnt/c`.
Điều này giúp chmod, symlink, signal và I/O gần VPS hơn. Repo
`C:\PROJECT\GP` vẫn là source workspace; release được đóng gói rồi cài sang
layout trên.

## 4. Các blocker phải xử lý trước deploy

### B1 — dependency chưa reproducible

`pyproject.toml` đang dùng lower bound và `install-release.sh` cài editable.
Hai lần deploy có thể lấy dependency khác nhau.

Gate:

- chọn và ghi Python patch version dùng cho local/VPS;
- tạo constraints/lock có phiên bản chính xác;
- build wheel;
- cài wheel non-editable vào virtualenv sạch;
- lưu `pip freeze`, SHA-256 wheel, commit SHA và Python version trong release
  manifest;
- dựng lại release từ manifest phải cho cùng dependency set.

Không đạt B1 thì môi trường chỉ được gọi là development rehearsal.

### B2 — migration Supabase chưa bao phủ đầy đủ

Repo có chuỗi migration đến
`supabase/migrations/202607020001_one_time_answer_feedback.sql`, trong khi
`deploy/daytona/apply-be11-supabase.sh` không phải runner tổng quát cho toàn bộ
schema hiện tại.

Gate:

- lập migration ledger theo thứ tự filename;
- backup DB trước migration;
- áp migration idempotent trên Supabase project staging;
- chạy `tools/ops/be_live_migration_verify.sql`;
- chạy smoke history, analytics, memory, clarification và feedback;
- ghi schema version/range tương thích vào release manifest;
- migration production phải backward-compatible với app release trước.

Startup app chỉ migrate SQLite; không được xem nó là Supabase migration runner.

### B3 — rollback mới kiểm tra chưa đủ sâu

Rollback phải kiểm tra:

- `/health/live`;
- `/health/ready`;
- corpus fingerprint/manifest đúng release;
- một retrieval smoke không ghi dữ liệu nhạy cảm;
- SQLite mở được và state còn sau restart;
- app release và corpus release rollback độc lập;
- hoàn tất trong 5 phút.

## 5. Các phase thực hiện

## Phase 0 — freeze và inventory

- [ ] Ghi commit SHA và xác nhận working tree.
- [ ] Chọn release ID và corpus release ID.
- [ ] Ghi CPU, RAM, disk free, Windows/WSL version và Ubuntu version.
- [ ] Kiểm tra Python 3.11+ bên trong WSL.
- [ ] Kiểm tra clock/timezone/NTP.
- [ ] Xác nhận Windows Firewall không mở port 8000 ra LAN.
- [ ] Quyết định ba staging hostname cho L2.
- [ ] Chuẩn bị credential staging; không dùng credential production nếu chưa
      có phê duyệt riêng.

Exit gate: inventory và domain map được ghi lại, không còn placeholder chưa có
owner.

## Phase 1 — baseline code và deterministic artifact

- [ ] Chạy:

```bash
python -m pytest tests/production
python -m pytest tests/test_traffic_rag_config.py \
  tests/test_traffic_rag_runtime_api.py \
  tests/test_traffic_rag_state_queue.py
python -m compileall -q traffic_rag tools tests
```

- [ ] Khóa dependency theo B1.
- [ ] Build backend wheel trong môi trường sạch.
- [ ] Nếu FastAPI phục vụ frontend cùng release: chạy `npm ci`,
      `npm run build`, rồi xác minh `frontend/dist/index.html` và assets.
- [ ] Scan artifact để loại `.env`, token, key, `.git`, cache, test data và
      local SQLite.
- [ ] Sinh release manifest và checksum.

Exit gate: test pass, artifact immutable, cài lại được, không chứa secret.

## Phase 2 — dựng layout WSL và corpus

- [ ] Tạo layout bằng `deploy/daytona/bootstrap.sh` hoặc một WSL-local wrapper
      chỉ tham số hóa path, không thay đổi contract.
- [ ] Cài artifact vào `app/releases/<release-id>`.
- [ ] Cài corpus vào `corpus/releases/<corpus-release-id>`.
- [ ] Xác minh SHA-256 và chạy:

```bash
python -m traffic_rag.corpus_release validate \
  /home/daytona/traffic-rag/corpus/releases/<corpus-release-id>
```

- [ ] Chuyển symlink `current` atomically.
- [ ] Đảm bảo state/SQLite nằm ngoài app release.
- [ ] Không dùng `data/state_store.db` làm production state.

Exit gate: app/corpus current hợp lệ, previous sẵn sàng nếu đã có release trước.

## Phase 3 — secrets và production config

- [ ] Copy từ `config/env-templates/production.env.template` sang file nằm
      ngoài repo:

```text
/home/daytona/traffic-rag/secrets/production.env
```

- [ ] `chmod 600` file secret.
- [ ] Dùng staging hostnames đồng bộ cho public/API/ops/allowed origin.
- [ ] Giữ docs disabled, bind loopback, 1 worker và BM25 rollback.
- [ ] Sinh session secret 64 hex và chat encryption key 32-byte base64.
- [ ] Không đưa secret vào command history, artifact, log hay file dưới repo.
- [ ] Chạy:

```bash
python -m traffic_rag.deploy_check \
  --env-file /home/daytona/traffic-rag/secrets/production.env
```

Lưu ý: preflight production bắt buộc Gemini, Turnstile, Cloudflare Access và
Telegram; khi history bật còn bắt buộc Supabase service role và encryption key.

Exit gate: deploy check pass, không placeholder, permissions đúng.

## Phase 4 — database

- [ ] Tạo backup Supabase staging trước migration.
- [ ] Áp toàn bộ migration theo ledger, không chỉ BE11/BE12A.
- [ ] Chạy migration verify SQL.
- [ ] Thực hiện restore vào DB cách ly và verify dữ liệu/schema.
- [ ] Khởi tạo SQLite runtime mới.
- [ ] Kiểm tra SQLite WAL, restart recovery và crash recovery.
- [ ] Không rollback DB bằng cách drop table/column khi incident; ưu tiên
      feature flag/app rollback và migration forward-compatible.

Exit gate: migration + isolated restore pass, schema tương thích current và
previous app.

## Phase 5 — Supervisor và L1 origin rehearsal

- [ ] Cài Supervisor trong WSL venv.
- [ ] Cài `cloudflared` Linux binary.
- [ ] Dùng `deploy/daytona/supervisord.conf`, chỉ tạo local variant nếu cần
      thay staging hostname/path; mọi khác biệt phải được ghi rõ.
- [ ] Chạy `deploy/daytona/preflight.sh`.
- [ ] Start Supervisor.
- [ ] Xác minh process tự restart khi Uvicorn bị terminate.
- [ ] Xác minh graceful stop tối đa 35 giây.
- [ ] Gọi health bằng đúng Host header:

```bash
curl -fsS -H 'Host: <api-staging-host>' \
  http://127.0.0.1:8000/health/live
curl -fsS -H 'Host: <api-staging-host>' \
  http://127.0.0.1:8000/health/ready
```

- [ ] Chạy retrieval smoke.
- [ ] Kiểm tra public/API/ops host routing fail closed.
- [ ] Kiểm tra log rotation 10 MB x 3, request correlation và redaction.
- [ ] Kiểm tra disk threshold và không có secret/prompt/JWT trong log.

Exit gate: cold start, ready, smoke, process restart và state recovery đều pass.

## Phase 6 — L2 Cloudflare edge rehearsal

- [ ] Tạo named tunnel staging, protocol HTTP/2, origin
      `http://127.0.0.1:8000`.
- [ ] Route ba hostname riêng; không route wildcard.
- [ ] Public/API/ops host separation hoạt động.
- [ ] Ops host bắt buộc Cloudflare Access JWT hợp lệ.
- [ ] Turnstile site/secret key chỉ chấp nhận staging public hostname.
- [ ] Test HTTPS, Secure `__Host-traffic_rag_session`, CSRF và exact CORS.
- [ ] Test SSE hoàn chỉnh qua edge.
- [ ] Test 401/403/429/503.
- [ ] Xác minh port 8000 không truy cập được từ LAN.
- [ ] Không cho browser gọi trực tiếp Gemini, R2, Supabase service role, raw
      PDF hoặc ops endpoint.

Exit gate: browser/API smoke qua HTTPS edge pass mà không nới security control.

## Phase 7 — observability và backup

- [ ] Test `/ops/health`, `/ops/metrics`, usage và safe report qua Access.
- [ ] Test Telegram alert và recovery.
- [ ] Đặt external dead-man monitor ngoài máy local; monitor chạy cùng máy
      không phát hiện được máy tắt.
- [ ] Quyết định rõ có bật backup loop hay scheduler khác:
      `traffic-rag-backup-loop` hiện `autostart=false`.
- [ ] Backup Supabase mã hóa lên R2 staging.
- [ ] Restore vào DB cách ly rồi verify.
- [ ] Backup SQLite bằng phương pháp consistent với WAL.
- [ ] Backup manifest app/corpus; không backup secrets chung với artifact.
- [ ] Xác minh freshness: backup <= 36 giờ, restore drill <= 8 ngày.

Exit gate: alert delivery/recovery và restore drill thực sự pass.

## Phase 8 — failure, rollback và reboot drill

- [ ] Kill Uvicorn: Supervisor tự phục hồi.
- [ ] Làm hỏng candidate config: preflight fail closed.
- [ ] Mô phỏng Gemini key pool unavailable: trả lỗi có kiểm soát/BM25 path.
- [ ] Rollback app bằng `deploy/daytona/rollback-app.sh`.
- [ ] Rollback corpus bằng `deploy/daytona/rollback-corpus.sh`.
- [ ] Sau mỗi rollback chạy ready + retrieval smoke, không chỉ live.
- [ ] Đo rollback RTO <= 5 phút.
- [ ] Restart WSL và kiểm tra phục hồi.
- [ ] Reboot Windows và kiểm tra startup strategy.
- [ ] Kiểm tra sleep/hibernate: máy cá nhân ngủ đồng nghĩa backend outage.

Nếu cần always-on, tạo Windows Task Scheduler để khởi động distro/entrypoint;
đây là local-only automation và phải được ghi rõ là khác VPS.

Exit gate: restart, crash, rollback và reboot có bằng chứng; limitation về
sleep/Windows host được chấp nhận.

## 6. Ma trận bằng chứng

| Gate | Bằng chứng tối thiểu | Kết quả |
|---|---|---|
| Baseline | pytest + compileall | Pending |
| Artifact | wheel hash + dependency freeze + manifest | Pending |
| Config | deploy_check output, secret permission | Pending |
| Corpus | validate output + fingerprint | Pending |
| DB | migration ledger + verify + isolated restore | Pending |
| Runtime | cold start, live, ready, retrieval smoke | Pending |
| Security | Host/CORS/CSRF/Turnstile/Access tests | Pending |
| Recovery | restart + SQLite WAL persistence | Pending |
| Backup | encrypted backup + isolated restore | Pending |
| Rollback | app/corpus rollback, ready, smoke, RTO | Pending |
| Observability | safe metrics + alert/recovery | Pending |
| Host lifecycle | WSL restart + Windows reboot | Pending |

Mỗi lần chạy tạo thư mục evidence ngoài source release:

```text
/home/daytona/traffic-rag/state/evidence/<run-id>/
```

Không lưu secret, raw prompt, raw answer, JWT hoặc provider payload trong
evidence.

## 7. Tiêu chí Go / No-Go

### Go cho `local_production_like_ready`

- [ ] Tất cả blocker B1-B3 đã đóng.
- [ ] L1 và L2 đều pass.
- [ ] Production config không placeholder, không wildcard.
- [ ] `/health/ready` pass sau cold start và sau rollback.
- [ ] Supabase migration/restore pass trên staging.
- [ ] SQLite còn nguyên sau restart/crash.
- [ ] Ops không truy cập được nếu thiếu Access.
- [ ] Backup và restore drill còn fresh.
- [ ] Alert delivery và recovery pass.
- [ ] App/corpus rollback độc lập, RTO <= 5 phút.
- [ ] Không phát hiện secret hoặc dữ liệu nhạy cảm trong artifact/log/evidence.

### No-Go

- dependency chưa khóa;
- migration ledger không khớp schema app;
- chỉ test `/health/live`;
- Uvicorn bind `0.0.0.0` hoặc port 8000 mở ra LAN;
- dùng wildcard CORS/host;
- tắt Turnstile/CSRF/Access để qua smoke;
- backup tồn tại nhưng chưa restore thử;
- rollback cần tải mới từ Internet;
- frontend/browser có thể thấy service-role key hoặc gọi private service;
- gọi local rehearsal là production dù chưa qua L2 edge.

## 8. Thứ tự triển khai đề xuất

```text
Freeze
  -> khóa dependency và build artifact
  -> WSL layout + corpus
  -> secret/config preflight
  -> Supabase migration + restore
  -> Supervisor L1
  -> Cloudflare L2
  -> monitoring + backup
  -> failure/rollback/reboot
  -> ký local_production_like_ready
  -> mới chuyển cùng artifact/runbook sang VPS
```

Ước lượng thực hiện:

- Phase 0-3: 0.5-1 ngày;
- Phase 4: 0.5-1 ngày, phụ thuộc Supabase staging;
- Phase 5-6: 0.5-1 ngày, phụ thuộc Cloudflare staging;
- Phase 7-8: 0.5-1 ngày;
- tổng: khoảng 2-4 ngày làm việc nếu credential/domain đã sẵn sàng.

## 9. Phản biện độc lập đã tiếp thu

Một sub-agent đã review độc lập, chỉ đọc repo. Các phản biện đã trở thành gate:

- không xem lower-bound dependency + editable install là reproducible;
- không xem script BE11 là migration runner đầy đủ;
- không dùng liveness thay cho readiness;
- không đặt active release trên `/mnt/c`;
- không xem localhost smoke là đã kiểm tra TLS/Access/Turnstile;
- không xem file backup là đủ nếu chưa restore cách ly;
- phải kiểm tra Windows reboot/sleep vì host local là máy cá nhân;
- phải khai báo schema compatibility để app rollback không vỡ sau migration.

## 10. Tài liệu và code nguồn

- `traffic_rag/config.py`
- `traffic_rag/deploy_check.py`
- `traffic_rag/api/app.py`
- `config/env-templates/production.env.template`
- `deploy/daytona/README.md`
- `deploy/daytona/preflight.sh`
- `deploy/daytona/supervisord.conf`
- `deploy/daytona/rollback-app.sh`
- `deploy/daytona/rollback-corpus.sh`
- `deploy/backup/README.md`
- `docs/07-production/traffic-rag-production-deployment-architecture.md`
- `docs/07-production/traffic-rag-production-vps-profile.md`
- `docs/07-production/traffic-rag-production-launch-campaign-plan-2026-07-03.md`

## 11. Quyết định cần owner xác nhận trước khi thực thi

- ba staging hostname dùng cho L2;
- Supabase project staging và restore target tách biệt;
- cho phép dùng Gemini/Turnstile/R2/Telegram staging credential;
- có cần máy local always-on sau rehearsal hay chỉ dùng làm pre-prod;
- có yêu cầu FastAPI phục vụ luôn frontend artifact trong local rehearsal;
- chấp nhận tạo dependency lock/constraints và WSL-local wrapper trong một
  change set tiếp theo.
