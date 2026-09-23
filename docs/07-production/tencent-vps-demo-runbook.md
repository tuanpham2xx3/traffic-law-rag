# Hướng dẫn triển khai demo trên Tencent Lighthouse VPS

Thông số đang dùng:

- VPS: Ubuntu, `119.28.117.177`, 2 vCPU / 2 GB RAM / 40 GB disk.
- FE: Vercel tại `https://pl.tuanpq.com`.
- BE: `https://apipl.tuanpq.com`.
- Origin BE: `127.0.0.1:8000`, chỉ Cloudflare Tunnel truy cập.
- Tiến trình: Supervisor, đúng 1 Uvicorn worker.
- SSH key local: `phapluat.pem`.

> `phapluat.pem` là khóa bí mật để đăng nhập VPS, không phải file cần deploy. Giữ
> file này trên máy cá nhân, không gửi lên VPS, Vercel, GitHub hoặc commit vào Git.
> Dự án đã ignore toàn bộ `*.pem`.

## 1. Đăng nhập từ PowerShell

Chạy tại thư mục có `phapluat.pem`:

```powershell
cd C:\PROJECT\GP-corpus-clean-v2
icacls .\phapluat.pem /inheritance:r
icacls .\phapluat.pem /grant:r "$($env:USERNAME):(R)"
ssh -i .\phapluat.pem ubuntu@119.28.117.177
```

Nếu SSH hỏi fingerprint ở lần đầu, kiểm tra IP là `119.28.117.177` rồi nhập
`yes`. Không dùng `sudo ssh` và không chép key vào `/opt/traffic-rag`.

## 2. Chuẩn bị VPS lần đầu

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip supervisor rsync curl
sudo mkdir -p /opt/traffic-rag/{app/releases,corpus/releases,source-pdfs,state,secrets,logs}
sudo chown -R ubuntu:ubuntu /opt/traffic-rag
python3 -m venv /opt/traffic-rag/venv
```

Nên có swap 1 GB cho VPS 2 GB RAM:

```bash
sudo fallocate -l 1G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Chỉ mở SSH trong Tencent Firewall. BE không cần public port `8000`; HTTPS đi qua
Cloudflare Tunnel. Nếu không dùng Tunnel thì phải thay bằng Caddy/Nginx và mở
`80/443`, nhưng không dùng đồng thời hai hướng.

## 3. Đưa code và dữ liệu lên VPS

Từ PowerShell local, tạo một release không chứa `.git`, `.env`, key hoặc cache:

```powershell
$release = Get-Date -Format 'yyyyMMdd-HHmmss'
git archive --format=tar.gz --output="traffic-rag-$release.tar.gz" HEAD
scp -i .\phapluat.pem ".\traffic-rag-$release.tar.gz" "ubuntu@119.28.117.177:/tmp/"
ssh -i .\phapluat.pem ubuntu@119.28.117.177 "mkdir -p /opt/traffic-rag/app/releases/$release && tar -xzf /tmp/traffic-rag-$release.tar.gz -C /opt/traffic-rag/app/releases/$release"
```

Cài dependency khi deploy lần đầu hoặc khi `pyproject.toml` đổi:

```powershell
ssh -i .\phapluat.pem ubuntu@119.28.117.177 "/opt/traffic-rag/venv/bin/pip install -U pip && /opt/traffic-rag/venv/bin/pip install /opt/traffic-rag/app/releases/$release"
```

Đồng bộ release corpus đã chốt và PDF dẫn chứng. Có thể dùng `scp`; các file cần
nằm ở:

```text
/opt/traffic-rag/corpus/releases/<corpus-release>/
/opt/traffic-rag/source-pdfs/
```

Sau khi upload:

```bash
ln -sfn /opt/traffic-rag/corpus/releases/<corpus-release> /opt/traffic-rag/corpus/current
```

Không chạy OCR, embedding hoặc Gemini local trên VPS này. Chỉ mang artifacts đã
build/verify từ máy local lên.

## 4. Tạo biến môi trường bí mật

Trên VPS:

```bash
cp /opt/traffic-rag/app/releases/<release>/deploy/tencent/runtime-public.env \
  /opt/traffic-rag/secrets/runtime.env
chmod 600 /opt/traffic-rag/secrets/runtime.env
nano /opt/traffic-rag/secrets/runtime.env
```

Thêm secret thật, không ghi vào Git:

```env
GEMINI_PROVIDER=antigravity
GEMINI_PRIMARY_MODEL=gemini-3.8-flash-high
GEMINI_ANTIGRAVITY_BASE_URL=http://127.0.0.1:8877/v1
# Không cấu hình GEMINI_API_KEY/GEMINI_API_KEYS; account pool và xoay quota
# do Antigravity proxy nội bộ quản lý.
TRAFFIC_RAG_SESSION_SECRET=<chuoi-ngau-nhien-dai>
```

Giữ các giá trị quan trọng:

```env
TRAFFIC_RAG_BIND_HOST=127.0.0.1
TRAFFIC_RAG_BIND_PORT=8000
TRAFFIC_RAG_ALLOWED_ORIGIN=https://pl.tuanpq.com
TRAFFIC_RAG_CORPUS_DIR=/opt/traffic-rag/corpus/current
TRAFFIC_RAG_SOURCE_PDF_DIR=/opt/traffic-rag/source-pdfs
TRAFFIC_RAG_UVICORN_WORKERS=1
```

Retriever ổn định để rollback là `bm25_safe_router`. Candidate mới đã đạt gate
Common Gold và 24/24 câu phí/đăng kiểm. Canary 5% giữ default/control/rollback ở
safe router và chỉ định tuyến nhóm câu pháp lý đủ điều kiện:

```env
TRAFFIC_RAG_DEFAULT_RETRIEVER=bm25_safe_router
TRAFFIC_RAG_ROLLBACK_RETRIEVER=bm25_safe_router
TRAFFIC_RAG_LIVE_CANARY_ENABLED=true
TRAFFIC_RAG_LIVE_CANARY_CAPTURE_ENABLED=true
TRAFFIC_RAG_LIVE_CANARY_PERCENT=5
TRAFFIC_RAG_LIVE_CANARY_CANDIDATE_RETRIEVER=bm25_location_locked_structural_completion
TRAFFIC_RAG_LIVE_CANARY_CONTROL_RETRIEVER=bm25_safe_router
TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_RETRIEVER=bm25_safe_router
TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_WINDOW_ID=structural-canary-v1
TRAFFIC_RAG_LIVE_CANARY_OBSERVATION_LOG=/opt/traffic-rag/logs/structural-canary-observations.jsonl
TRAFFIC_RAG_LIVE_CANARY_ROUTER_ACCESS_LOG=/opt/traffic-rag/logs/structural-canary-router.jsonl
TRAFFIC_RAG_LIVE_CANARY_ROLLBACK_LOG=/opt/traffic-rag/logs/structural-canary-rollback.jsonl
```

Nếu có lỗi, bật kill switch và restart; toàn bộ request quay về safe router:

```env
TRAFFIC_RAG_LIVE_CANARY_KILL_SWITCH=true
```

## 5. Chạy BE bằng Supervisor

```bash
ln -sfn /opt/traffic-rag/app/releases/<release> /opt/traffic-rag/app/current
sudo cp /opt/traffic-rag/app/current/deploy/tencent/supervisor-traffic-rag.conf.example \
  /etc/supervisor/conf.d/traffic-rag-api.conf
chmod +x /opt/traffic-rag/app/current/deploy/tencent/run-api.sh
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl restart traffic-rag-api
sudo supervisorctl status traffic-rag-api
```

Kiểm tra log và origin:

```bash
tail -n 100 /opt/traffic-rag/logs/api.log
tail -n 100 /opt/traffic-rag/logs/api-error.log
curl -i -H 'Host: apipl.tuanpq.com' http://127.0.0.1:8000/health/live
```

## 6. Cloudflare Tunnel và domain

Repo đã có `deploy/tencent/cloudflared-config.yml` với tuyến:

```text
apipl.tuanpq.com -> http://127.0.0.1:8000
```

Đặt config tại `/etc/cloudflared/config.yml`, credential JSON tại đường dẫn ghi
trong config, rồi:

```bash
sudo systemctl enable cloudflared
sudo systemctl restart cloudflared
sudo systemctl status cloudflared --no-pager
curl -i https://apipl.tuanpq.com/health/live
```

Trên Vercel, FE cần:

```env
VITE_TRAFFIC_RAG_API_BASE=https://apipl.tuanpq.com
```

Sau khi đổi biến, redeploy FE.

## 7. Chạy thêm bot

Bot Telegram/Discord nên là process nhẹ và gọi BE nội bộ:

```text
Bot webhook/polling -> http://127.0.0.1:8000 -> RAG/Gemini
```

Không để bot nạp thêm một bản corpus hoặc tạo BE thứ hai. Tạo Supervisor program
riêng, giới hạn một process và đặt token bot trong `/opt/traffic-rag/secrets/`.
Với kiến trúc này bot thường chỉ tốn thêm khoảng 50–150 MB RAM.

## 8. Kiểm tra nghiệm thu

```bash
free -h
df -h
sudo supervisorctl status
systemctl is-active cloudflared
curl -i https://apipl.tuanpq.com/health/live
```

Sau đó kiểm tra từ trình duyệt:

1. Mở `https://pl.tuanpq.com`.
2. Tạo cuộc chat mới và hỏi một câu Gold.
3. Kiểm tra phản hồi streaming.
4. Bấm citation và xác nhận PDF mở đúng file, đúng trang.
5. Kiểm tra CORS, cookie phiên và tiếp tục hội thoại sau khi reload.

## 9. Rollback release

```bash
readlink -f /opt/traffic-rag/app/current
ln -sfn /opt/traffic-rag/app/releases/<release-cu> /opt/traffic-rag/app/current
sudo supervisorctl restart traffic-rag-api
```

Rollback retriever chỉ cần sửa `runtime.env` về `bm25_safe_router` rồi restart.
Không xóa release cũ trước khi bản mới qua smoke test.

## Checklist bảo mật

- Không commit hoặc upload `phapluat.pem`.
- Không đặt Gemini key/token bot trong source code hay Vercel FE.
- Secret file trên VPS phải `chmod 600`.
- Port 8000 chỉ bind `127.0.0.1`.
- Một Uvicorn worker cho VPS 2 GB RAM.
- Backup `runtime.env`, SQLite state và PDF nguồn ra nơi khác.
- Theo dõi RAM/log sau mỗi lần đổi corpus hoặc retriever.
