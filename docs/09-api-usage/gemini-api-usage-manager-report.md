# Báo cáo bổ sung quản lý quota Gemini theo project

Ngày thực hiện: 30/06/2026.

## Phạm vi

Bổ sung bộ đếm request bền vững theo `project_id + model_id`, chủ động chuyển
sang key thuộc project tiếp theo khi đạt ngưỡng nội bộ trước quota Gemini.
RPD reset lúc 00:00 Pacific Time (`America/Los_Angeles`) và tự xử lý DST.

Bổ sung quản lý token: ước lượng input trước provider call để chặn ở ngưỡng
225.000 TPM, sau đó đối soát và lưu input/output/thought/total token thực từ
`usageMetadata`.

Bổ sung reservation hai giai đoạn, model profile JSON, router role nội bộ,
utilization alerts và protected endpoint `/ops/api-usage`.

## Artifact

- `traffic_rag/api_usage/tracker.py`: reserve RPM/RPD nguyên tử bằng SQLite.
- SQLite schema tự migrate thêm các cột token khi mở database cũ.
- `traffic_rag/api_usage/__main__.py`: lệnh xem trạng thái và dọn dữ liệu cũ.
- `traffic_rag/runtime/gemini.py`: tích hợp bộ đếm vào vòng chọn key.
- `config/gemini.keys.env.example`: cấu hình project mapping và threshold.
- `tests/test_gemini_api_usage.py`: test cửa sổ phút/ngày, persistence, xoay
  project và chống lưu key thô.

## Cấu hình

Profile production của Gemini 3.1 Flash-Lite là 12 RPM, 450 RPD và 225.000 input
TPM. Hai Gemma dùng 12 RPM, 1.350 RPD và không chặn TPM; tracker vẫn ghi nhận
token thực tế. Các key cùng Google project phải dùng cùng label trong
`GEMINI_API_PROJECTS`.

## Kiểm thử

Lệnh:

```powershell
py -3 -m pytest -q tests/test_gemini_api_usage.py tests/test_gemini_runtime.py
```

Sau khi bổ sung kiểm thử reset Pacific Time, thought/final response, TPM và
usage reconciliation: `17 passed` cho nhóm usage/Gemini runtime.

Sau reservation hai giai đoạn, profile, router và ops endpoint, regression toàn
repo: `472 passed`.

## Đánh giá và rủi ro còn lại

- Không lưu raw API key; database chỉ chứa project label và model ID.
- Bộ đếm được giữ qua restart và reserve bằng transaction SQLite.
- Bộ đếm nội bộ chỉ quản lý request do service này phát sinh. Request dùng cùng
  project từ hệ thống khác không thể được biết trước; lỗi quota thật từ Google
  vẫn kích hoạt cooldown/rotation cũ.
- Chặn TPM dùng ước lượng bảo thủ trước request; số thực chỉ có sau response.
  Request từ hệ thống khác vẫn có thể khiến Google chạm quota trước bộ đếm local.
- Google áp quota ở cấp project, không phải từng key. Mapping sai project label
  có thể khiến bộ đếm đánh giá quota cao hơn thực tế.

## Hướng tiếp theo

Sau khi khai báo project mapping trong file secret thật, chạy
`py -3 -m traffic_rag.api_usage` để xác nhận từng project xuất hiện đúng.

`UsageAlertMonitor` trong `traffic_rag.monitoring` đã nối snapshot quota với
alert transition có suppression/recovery và băm project/model identifiers.
FastAPI chạy monitor bằng background task, cấu hình Telegram transport từ
production secret và dừng task theo lifespan; không dispatch mạng trên request
path. Ops dashboard đọc endpoint bảo vệ để hiển thị quota và reset time.
