# Bàn giao 50 slot soạn nháp cho Luna

Ngày 2026-11-03: `reports/all33-luna-draft50-release-v1` đạt
`READY_FOR_LUNA_DRAFT50`. Chỉ được **soạn nháp**, chưa được admission TRAIN,
train model hoặc tuyên bố hoàn tất coverage toàn bộ 33 văn bản.

- 50 fact / 50 source unit thuộc 13 văn bản. Khóa quote, parent/actor, hash
  Markdown, vị trí ký tự, hash PDF và trang vật lý theo từng phần PDF.
- Loại hai scope TT73 relation-protected; thay bằng SR065 và SR069 sau khi
  đọc nguồn và nội dung gần nhất. Không mở khóa văn bản để lấp quota.
- 56 cặp gần trùng được Codex tự review với lý do riêng; không phải kiểm chứng
  độc lập hoặc chứng nhận không trùng nghĩa tuyệt đối. Receipt không cấp nhãn negative.
- Component chứa văn bản protected tiếp tục quarantine trong derivative mới.
  Không sửa proposal gốc hoặc Gold/heldout. Gold cũ chỉ là observed regression
  cho revision này; chưa chứng nhận đánh giá mới độc lập.
- Luna đã soạn 50 câu hỏi và đáp án source-relative trong
  `reports/luna-draft50-output-v2/questions.jsonl`; output hash
  `c5f8d3f2bfc310ed9466ccc542b0f571`.
- Harness kiểm tra 0 lỗi schema, slot, hash binding và token. Câu hỏi về niên hạn
  được chỉnh để không thêm ý “còn lại”. Đây vẫn là draft; 0 admission mới. TRAIN
  vẫn 332/1041. Chưa có nhãn/negative và exact runtime positive chưa được duyệt.
- Đối soát runtime sau đó: `reports/luna-draft50-train-readiness-audit-v1/`
  trả `HOLD_NOT_TRAIN_READY`: 6 quote có mặt nguyên vẹn trong runtime chunk
  (còn phải review), 5 slot cần dò alignment thủ công, 39 slot thuộc văn bản
  chưa có trong corpus runtime hiện tại; 0/50 có negative đã duyệt, 0/50 đủ
  TRAIN. Vì vậy lượt soạn này nhanh do nó mới tạo draft từ fact seed, không phải
  quy trình semantic/runtime/negative admission.

## Hai cổng khác nhau

`all33_luna_draft_release` cho phép viết nháp giới hạn 50 slot.
`all33_wave_authoring_preflight` vẫn STOP: denominator ngữ nghĩa, closure toàn
cục, allocation và full split freeze chưa hoàn tất. Không đánh dấu các cờ này
PASS từ cổng nháp. Nếu mục tiêu là **50 câu được nhận vào TRAIN**, chưa done.

## Luna thực hiện

Chạy từ `C:\PROJECT\GP`:

```powershell
.\.venv\Scripts\python.exe -m tools.data.all33_luna_draft_release
```

Chỉ tiếp tục khi `READY_FOR_LUNA_DRAFT50`, `errors: []`. Không chạy `--prepare`
lại vì release bất biến. Đọc `worker-job.jsonl` và `policy.json` trong release.
Không đọc câu hỏi Gold/heldout để phỏng theo. Ghi vào thư mục output mới, ví dụ
`reports/luna-draft50-output-v1/questions.jsonl`; không sửa release.

Mỗi dòng chỉ có bốn trường:

```json
{"slot_id":"AUTHOR50-001","seed_sha256":"copy from worker-job","question":"Câu hỏi có dấu, rõ chủ thể và trường hợp?","expected_answer":"Chỉ dùng fact và evidence của slot."}
```

Mỗi slot một câu; giữ đúng phương tiện, chủ thể, đơn vị, khoảng giá trị, điều
kiện và phiên bản nguồn. Không tự thêm fact/quote/negative/nhãn/split. Không lấy
nháp cũ lấp quota. Query tối đa 64 token, query/evidence tối đa 384 theo tokenizer
đã khóa. Làm lần lượt 10 slot mỗi phần, tiếp tục tới 50 nếu nguồn không lỗi.
Nếu lỗi nguồn, ghi rõ blocker; không bịa hoặc nới gate để đủ số lượng.

```powershell
.\.venv\Scripts\python.exe -m tools.data.all33_luna_draft_release --check-output reports/luna-draft50-output-v1/questions.jsonl
```

`DRAFT_SHAPE_PASS_SEMANTIC_REVIEW_REQUIRED` chỉ kiểm identity/schema/token.
Đáp án sai vẫn có thể qua shape gate; không gọi đây là semantic PASS.

## Sau bản nháp

Review câu hỏi/positive theo nguồn; đối chiếu exact runtime chunk; kiểm trùng
fact và quan hệ sửa đổi; bảo vệ eval; tạo rồi review negative không chứa fact
đáp án; hoàn tất full admission gate trong derivative mới. Chỉ sau đó mới đếm
câu TRAIN và đề xuất huấn luyện. Không tự nhận nháp vì máy kiểm tra shape PASS.

## Kiểm thử harness

31 test pass: contract thật; duplicate; split sai; receipt thiếu/cũ; văn bản bị
bảo vệ; cờ admission sai; evidence/hash bị sửa; output thiếu/thừa, seed sai,
tự thêm nhãn, quá token, đáp án rỗng; kèm regression parser và lineage repair.
Release thật kiểm tra 0 lỗi. Không yêu cầu người dùng duyệt lỗi cơ học.
