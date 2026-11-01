# Question Controller Consolidation Design

## Intent

Loại bỏ việc báo cáo chồng chéo giữa câu đúng nguồn, câu đã qua gate và câu đã được nhận vào TRAIN. Hệ thống phải có đúng một controller hiện hành; mọi số liệu TRAIN chỉ được đọc từ controller đó.

## Goals

- Phân loại toàn bộ artifact câu hỏi thành `CURRENT`, `HISTORICAL` hoặc `INVALIDATED_DO_NOT_USE`.
- Theo dõi riêng ba tầng `source_valid`, `gate_valid`, `train_admitted` cho từng câu.
- Migrate theo một chuỗi hash-pinned duy nhất: source → chunk/family → bounded unit → candidate labels → split/protected witness → controller.
- Thử nghiệm trên pilot 5 câu đại diện trước khi mở migration 100 câu.
- Không gọi LLM, Gemini hay 9Router trong migration; `provider_calls` phải bằng 0.
- Giữ nguyên byte của ledger 613 unit, V72 và merged100; mọi sửa đổi là derivative mới.

## Non-goals

- Không sinh thêm câu hỏi.
- Không train hoặc chọn model.
- Không hạ gate để tăng số câu admission.
- Không mở nội dung Gold/test hoặc dùng chúng làm TRAIN.
- Không chứng nhận hiệu lực pháp luật hiện hành.

## Chosen Approach

Dựng controller revision mới và migration có kiểm soát. Artifact cũ vẫn tồn tại để truy vết nhưng không được tham gia metric hiện hành nếu registry không đánh dấu `CURRENT`.

Đã loại hai hướng khác:

- Vá tiếp từng report v1–v7: nhanh nhưng tiếp tục cho phép nhiều nguồn sự thật.
- Bỏ bộ 100 và sinh lại: lãng phí dữ liệu đúng nguồn và không sửa nguyên nhân thiết kế.

## State Contract

Mỗi question row có ba boolean tích lũy, bắt buộc là boolean thật:

- `source_valid`: query/facts/quotes và positive được pin vào source/chunk hiện hành.
- `gate_valid`: đã có unit mapping, rejudge labels, pair ≤384, exact split và protected-scope witness; giá trị này chỉ được true khi `source_valid` true.
- `train_admitted`: được controller hiện hành nhận; giá trị này chỉ được true khi `gate_valid` true.

Ngoài ra row có đúng một terminal `disposition`: `TRAIN_ADMITTED` hoặc `BLOCKED`. Row `BLOCKED` phải có blocker code cụ thể nhưng vẫn có thể có `source_valid=true`, nhờ đó báo cáo không đánh đồng dữ liệu đúng nguồn với dữ liệu đã vào TRAIN. Không dùng từ “pass” đứng riêng.

## Single Source of Truth

`reports/question-pool-controller-v2/current-controller.json` là pointer duy nhất. Nó pin:

- controller revision path và SHA-256;
- artifact registry path và SHA-256;
- parent V72, merged100, ledger613 và parser revision;
- provider calls;
- counts cho `SOURCE_VALID`, `GATE_VALID`, `TRAIN_ADMITTED`, `BLOCKED`.

Verifier phải fail nếu pointer thiếu, hash lệch, có hơn một artifact `CURRENT`, hoặc metric được lấy từ report khác.

## Pilot Five

Pilot cố định gồm năm dạng rủi ro, pin bằng ID và parent question hash từ merged100:

1. `unified37-pilot-b01-001`, full scope, `c473ff073426a653f2c9e2ef3923b559b546332c4e7829e6fa7e640c5cfd7666`;
2. `unified37-b02-a-041`, scoped subset, `fd19df8ec80eca34fb2c166d65283a636ac87f4842824c9f53f9f918a596df9c`;
3. `unified37-pilot-b01-003`, multi-unit, `41ab1593cc4e32e1f5a1b7231ea047a797356d431e4975bad8d7b4b3d6b3fa20`;
4. `unified37-pilot50-038`, ND-67 unit gap, `9ab7ff408e004cdd15ce1f77bf7c556e48caae762955ce9963652d5bdf4b01d4`;
5. `unified37-b02-a-030`, ND-156 Appendix I rebind, `5bfc4e0f02237f2a16c698d5a7a19092a5bac9b55fa014882ff34a3f3d77f07b`.

Chỉ mở migration 100 khi 5/5 có terminal disposition, không dùng family cũ sai, provider calls bằng 0, và mọi row hoặc `TRAIN_ADMITTED` hoặc `BLOCKED` với blocker đã kiểm chứng. Pilot không bắt buộc 5/5 admission; mục tiêu là chứng minh flow phân loại đúng và không báo sai.

## Migration Rules

- Ledger 613 bất biến. Unit mới/revision đi vào ledger derivative, pin parent hash và source quote.
- Question cũ không bị ghi đè. Rebind tạo row derivative với parent question hash.
- Sau fact hoặc family revision, verdict candidate cũ bị vô hiệu và tất cả candidate liên quan phải rejudge.
- Partial không được dùng làm negative; negative phải hỗ trợ 0 required facts và dedup theo nội dung.
- Candidate admission boolean không thay exact split witness row.
- Thiếu witness hoặc protected binding phải `BLOCKED`, không suy diễn từ việc registry không chứa family.
- Gold/test identity mapping và split membership được báo riêng; không mở question text.

## Acceptance

Plan hoàn thành khi:

- Registry phân loại mọi artifact dùng trong migration và chỉ có một `CURRENT` controller.
- Pilot 5 qua verifier và cho kết quả tái lập byte-for-byte.
- 100/100 câu có lifecycle state cuối cùng và blocker/disposition cụ thể.
- Không còn question derivative tham chiếu family Điều 29 cho hai note ND-156.
- Hai fact ND-67 có unit derivative hoặc bị `BLOCKED` với bằng chứng thật.
- Mọi câu `TRAIN_ADMITTED` có source, unit, label, token, split và protected witness cùng revision.
- Báo cáo cuối chỉ lấy counts từ current controller và provider calls bằng 0.
- Toàn bộ test, manifest hash và Git-index blob check đạt; thay đổi được commit theo từng checkpoint.

## Stop Conditions

- `DONE`: mọi acceptance condition đạt.
- `STOP_NOT_MET`: dữ liệu vẫn được phân loại đầy đủ nhưng một câu thiếu nguồn/split/protected evidence thật sự; câu đó giữ `BLOCKED`, không hạ gate. Plan vẫn tiếp tục với các câu độc lập.
