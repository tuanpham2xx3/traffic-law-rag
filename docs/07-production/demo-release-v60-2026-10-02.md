# Demo release v60 — 2026-10-02

## Trạng thái chốt

- FE: `https://pl.tuanpq.com`
- BE: `https://apipl.tuanpq.com`
- PDF: `https://pdf.tuanpq.com`
- Daytona sandbox: `75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7`
- Runtime live trước khi đóng gói: `/home/daytona/traffic-rag/app/releases/rag-v56-speed-range`
- Gold artifact: `data/laws/eval/live_playwright_gold/20261002-gold-v60-final`

Gold v60 đạt 15/15 terminal, fact recall 1.0, citation recall 1.0,
citation precision 1.0, refusal 3/3, P50 3.729 giây, P95 9.158 giây và
không có hard failure.

Sau khi bổ sung URL PDF R2 theo trang, Gold v61 tiếp tục đạt 15/15 terminal,
fact recall 1.0, citation recall/precision 1.0, refusal 3/3, P50 4.689 giây,
P95 10.896 giây và không có hard failure. Runtime production hiện là
`/home/daytona/traffic-rag/app/releases/rag-v60-pdf-citation`.

Kiểm thử local đạt 126/126 FE, lint/build thành công và 1.556/1.556 BE.

## Phạm vi release

Canonical snapshot dùng để rollback/tái tạo đúng runtime đã chạy Gold là:

- `reports/releases/rag-v60-live-runtime.zip`
- SHA-256: `05cc297015fe031d2082585113cb02c6ad195ecdb7ca248ef7dbc923925f97f5`
- manifest: `reports/releases/rag-v60-live-runtime.manifest.json`

Snapshot này được lấy trực tiếp từ runtime live sau hotfix. Đây là bản được phép
promote/rollback. `rag-v60-gold-pass.zip` là overlay tạo từ source local để kiểm
tra tính tái lập; không promote overlay đó vì candidate cho thấy local retriever
v2 chưa chứa toàn bộ tối ưu `v3-text-normalized` đang chạy trên live.

Hotfix PDF tái lập nằm tại `reports/releases/rag-v60-pdf-citation-hotfix.zip`,
SHA-256 `d21f73a504320eac055a31bad646fdade2ddbfa862c9feb01e95450a80d9c2d2`.
Nó chỉ thay `traffic_rag/runtime/citations.py` trên canonical snapshot.

Runtime overlay chỉ chứa `traffic_rag/`. Corpus, PDF, secret và state không nằm
trong archive ứng dụng:

- corpus giữ tại `/home/daytona/traffic-rag/corpus/current`;
- PDF giữ tại R2 và `/home/daytona/traffic-rag/source-pdfs` nếu cần fallback;
- secret giữ tại `/home/daytona/traffic-rag/secrets`, quyền truy cập 600;
- state/log không được copy vào release.

Tạo overlay tái lập:

```powershell
python tools/deploy/build_runtime_overlay.py `
  --root . `
  --release-id rag-v60-gold-pass `
  --output reports/releases/rag-v60-gold-pass.zip `
  --manifest reports/releases/rag-v60-gold-pass.manifest.json
```

Archive có timestamp cố định, danh sách file, kích thước và SHA-256 cho từng
file. Chạy lại trên cùng source phải tạo cùng SHA-256.

## Quy trình promote an toàn

1. Giải nén vào release mới, không ghi đè release đang live.
2. Dùng cùng virtualenv, corpus và secret hiện hành.
3. Chạy `deploy/daytona/preflight.sh` và smoke nội bộ.
4. Khởi động candidate ở port riêng, chạy Gold/functional/security.
5. Chỉ đổi `app/current` khi toàn bộ gate xanh.
6. Sau promote, kiểm tra `/health/ready`, FE chat, citation và PDF đúng trang.
7. Giữ release trước đó để rollback nguyên tử.

Rollback: đổi `app/current` về release trước, restart API loop, sau đó kiểm tra
`/health/ready`. Không rollback corpus trừ khi manifest corpus cũng thay đổi.

## Rủi ro còn lại

- Chưa chạy soak test dài nhiều giờ để phát hiện rò rỉ tài nguyên.
- Timeline hiệu lực, sửa đổi và bãi bỏ văn bản vẫn là hạng mục sau demo.
- Daytona live từng có hotfix trực tiếp; mọi promote tiếp theo phải đi qua
  overlay/manifest để loại bỏ sai lệch giữa local và server.
