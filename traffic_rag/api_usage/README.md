# Gemini API usage manager

Tài liệu handoff cho agent/backend developer làm việc với bộ quản lý quota
Gemini tại `traffic_rag/api_usage`.

## Mục tiêu

Module đếm số request theo cặp:

```text
project_id + model_id
```

Trước mỗi lần gọi Gemini, runtime phải `reserve()` một request. Nếu project hiện
tại đã đạt ngưỡng RPM hoặc RPD, runtime không gọi provider bằng key đó mà thử key
thuộc project tiếp theo.

Quota Gemini được áp dụng theo **Google project**, không phải từng API key. Vì
vậy nhiều key thuộc cùng project bắt buộc phải dùng cùng một project label.

## Cấu trúc

```text
traffic_rag/api_usage/
├── __init__.py       # Public exports
├── __main__.py       # CLI xem trạng thái và cleanup
├── tracker.py        # SQLite counter và reserve nguyên tử
└── README.md         # Tài liệu này
```

Tích hợp runtime nằm trong:

```text
traffic_rag/runtime/gemini.py
```

## Luồng xử lý

```text
GeminiRuntime.generate()
    ↓
chọn key theo round-robin
    ↓
UsageTracker.reserve(project_id, model_id)
    ├── còn quota → tạo reservation pending → gọi Gemini
    └── hết quota → bỏ qua key/project → thử project tiếp theo
```

Nếu Google vẫn trả lỗi `429`, cơ chế cooldown/rotation cũ tiếp tục xử lý. Bộ đếm
nội bộ không thay thế rate-limit response từ Google.

Reservation có hai pha:

```text
reserve
├── provider chưa được gọi, gate từ chối → cancel, hoàn lại request/token
└── provider đã được gọi
    ├── có usageMetadata → commit số token thật
    └── lỗi/không metadata → commit số ước lượng
```

Reservation lưu chính xác cửa sổ phút/ngày ban đầu. Response đi qua thời điểm
reset vẫn được đối soát vào đúng cửa sổ đã reserve.

## Cấu hình

File secret local:

```text
config/gemini.keys.env
```

Ví dụ:

```env
GEMINI_PROVIDER=google_gemini
GEMINI_PRIMARY_MODEL=gemini-3.1-flash-lite
GEMINI_API_KEYS=KEY_A1,KEY_A2,KEY_B1
GEMINI_API_PROJECTS=project-a,project-a,project-b

GEMINI_USAGE_TRACKING_ENABLED=true
GEMINI_USAGE_DATABASE_PATH=state/gemini_api_usage.sqlite3
GEMINI_USAGE_PROFILES_PATH=config/gemini.usage-profiles.json
GEMINI_USAGE_RPM_LIMIT=12
GEMINI_USAGE_DAILY_LIMIT=450
GEMINI_USAGE_TPM_LIMIT=225000
```

Thứ tự trong `GEMINI_API_PROJECTS` phải khớp với `GEMINI_API_KEYS`:

| API key | Project label | Ý nghĩa |
|---|---|---|
| `KEY_A1` | `project-a` | Key thứ nhất của project A |
| `KEY_A2` | `project-a` | Key thứ hai, vẫn dùng chung quota project A |
| `KEY_B1` | `project-b` | Project độc lập, có quota riêng |

Nếu số project label khác số key, application fail-fast khi đọc config.

Nếu không khai báo `GEMINI_API_PROJECTS`, runtime dùng hash rút gọn của key làm
project ID. Cách này an toàn về secret nhưng không gom được nhiều key cùng một
Google project, vì vậy production nên luôn khai báo mapping.

## Giới hạn hiện tại

Profile hiện tại:

```text
gemini-3.1-flash-lite: 12 RPM / 225.000 TPM / 450 RPD
gemma-4-26b-a4b-it:   12 RPM / Unlimited TPM / 1.350 RPD
gemma-4-31b-it:       12 RPM / Unlimited TPM / 1.350 RPD
```

RPD và TPM hữu hạn dùng 90% quota dự kiến để có khoảng an toàn; RPM của cả ba
model được giữ ở 12 theo quyết định vận hành.

Module ước lượng input token trước request để chủ động chặn ở 225.000 TPM cho
Gemini 3.1 Flash-Lite. Sau
response, số ước lượng được đối soát bằng `usageMetadata` và lưu riêng input,
output/candidate, thought và total token.

TPM của Gemini được chặn theo input token. Với hai Gemma, tracker vẫn lưu số
token thực tế để quan sát nhưng không dùng token làm điều kiện chặn.

## Thời điểm reset

RPD reset lúc:

```text
00:00 America/Los_Angeles (Pacific Time)
```

Code dùng `zoneinfo.ZoneInfo("America/Los_Angeles")`, tự xử lý PST/PDT. Không
đổi logic reset sang giờ Việt Nam và không dùng offset UTC cố định.

RPM dùng cửa sổ phút theo epoch. SQLite reserve bằng `BEGIN IMMEDIATE` để tránh
hai worker đồng thời cùng vượt ngưỡng.

## Dữ liệu và bảo mật

SQLite chỉ lưu:

- Project label.
- Model ID.
- Loại cửa sổ `minute` hoặc `day`.
- Thời điểm bắt đầu cửa sổ.
- Số request và input/output/thought/total token.

Không lưu API key, prompt, query, response hoặc thông tin người dùng. Không thêm
raw API key vào log, metadata hay exception.

## Lệnh vận hành

Xem mức dùng project của model hiện tại:

```powershell
py -3 -m traffic_rag.api_usage
```

Ví dụ output:

```text
Model: gemini-3.1-flash-lite
Project RPM TPM(input) RPD Tokens/day (in/out/thought/total)
project-a 4/12 1200/200000 120/400 40000/8000/3000/51000
project-b 0/12 0/200000 0/400 0/0/0/0
```

Xóa các cửa sổ cũ hơn retention:

```powershell
py -3 -m traffic_rag.api_usage --cleanup
```

Không xóa file SQLite trong khi backend đang chạy.

Protected ops endpoint:

```text
GET /ops/api-usage
Host: opshoidapgiaothong.pqt69.site
```

Endpoint yêu cầu Cloudflare Access owner giống các route `/ops` khác. Nó trả
RPM/TPM/RPD, utilization, thời điểm reset và mức cảnh báo `normal`, `notice`
(70%), `warning` (85%), `critical` (90%). Không trả API key hay nội dung request.

## Kiểm thử

```powershell
py -3 -m pytest -q tests/test_gemini_api_usage.py tests/test_gemini_runtime.py
```

Các test quan trọng:

- Chặn đúng ngưỡng RPM.
- Reset RPD đúng nửa đêm Pacific Time.
- Nhiều key cùng project dùng chung counter.
- Xoay sang project tiếp theo.
- Counter còn nguyên sau process restart.
- Database không chứa raw API key.
- TPM chặn theo token ước lượng trước request.
- `usageMetadata` đối soát số token thật sau response.
- Cancel reservation khi pre-provider gate từ chối.
- Commit đúng cửa sổ khi response đi qua mốc reset.

## Quy tắc khi mở rộng

1. Luôn reserve trước provider call, không tăng counter sau khi request đã gửi.
2. Không dùng API key làm khóa SQLite.
3. Giữ transaction reserve nguyên tử.
4. Mọi thay đổi timezone phải có test qua mốc PST/PDT.
5. Nếu đổi cách ước lượng token, phải giữ bước reconcile bằng `usageMetadata`.
6. Nếu thêm model profile, khóa quota vẫn phải gồm cả project và model.

## Model roles đã chốt

- RAG/pháp luật: `gemini-3.1-flash-lite`.
- Việc vặt mặc định: `gemma-4-26b-a4b-it`.
- Việc vặt khó/fallback: `gemma-4-31b-it`.

Gemma 4 trả reasoning trong response parts có `thought=true`. Runtime phải chỉ
parse final parts; logic này nằm tại `final_response_text()` trong
`traffic_rag/runtime/gemini.py`.

Profile được quản lý tại `config/gemini.usage-profiles.json`. Router vai trò nội
bộ nằm tại `traffic_rag/runtime/model_roles.py` và chỉ nhận task role do backend
gán; router không tự đọc/phân loại raw user query.
