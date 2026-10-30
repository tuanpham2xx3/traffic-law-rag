# Checkpoint khóa rủi ro nguồn và coverage

Gate `STOP_NOT_MET_PROVIDER_LATENCY` áp dụng kế hoạch duyệt coverage theo lô18/6 đoạn, không phải kết luận mọi luồng provider đã chết hoặc hết quota. Hai lượt timeout90.16/90.12giây không có wire; lượt nhỏ3đoạn cuối đã trả lời16.05giây. Theo quyết định root, không mở thêm182lượt để vét dữ liệu ở checkpoint này.

## Nguồn

Đã đối chiếu208hash đầu vào của supported-split-proof-v1, tất cả khớp; verifier chỉ đọc của hai package nguồn/sổ coverage trả về `[]`. Giữ40ID/10family trong `source-block-ledger.jsonl`, cấm làm đoạn hỗ trợ và đoạn không hỗ trợ đáp án ở mọi split. `dataset-source-eligible138.jsonl` là derivative chỉ giữ138ID còn lại; không giao ID/family với40ID bị khóa. Đây là chặn có hiệu lực trong derivative, chưa phải giải quyết quan hệ pháp luật. Root gắn helper chặn vào gate dữ liệu. Không kết luận Gold leakage từ thiếu closure; không chứng nhận hiệu lực hiện hành. Nguyên văn amendment và artifact cũ giữ nguyên.

## Ngữ nghĩa coverage

Phạm vi đóng:613 fact Silver,555 đoạn nguồn,92family đã đủ điều kiện nguồn tại bước trước; không phải toàn corpus. Đã duyệt thực13fact/9đoạn: đúng chủ thể, nghĩa vụ, điều kiện, phạm vi liệt kê, lĩnh vực và quote nhìn thấy trong đoạn nguồn; wire thực `gemini-3.8-flash-n`, finish_reason `stop`, đúng ID/schema, bằng chứng substring và request/packet/prompt hash.10fact đầu có thêm đối chiếu độc lập Codex /root/source_coverage_risks. Duyệt coverage fact không phải xét đầy đủ câu hỏi reranker hoặc hiệu lực hiện hành.

600fact/546đoạn chưa duyệt được giữ `unreviewed_blocked`, không gọi sạch. Cả613fact đều `dataset_eligible=false`, `train_admitted=false`;13fact được duyệt chưa được promote. Chưa có denominator được chứng nhận, taxonomy freeze hay TRAIN.

Có4lượt coverage mới, tổng83,719reservation giữ nguyên;2lượt thành công báo17,284token (14,096prompt/3,188completion; reasoning5,114theo provider). Usage của2lượt timeout chưa biết, không quy về0. Cap700request/15triệu reservation được root duyệt cho revision nhỏ, giữ lịch sử cộng dồn; không reset.

## Lệnh và bằng chứng

- `py .../semantic-smaller-v2/review.py prepare`, `pilot`, `run`: pilot6đoạn PASS45.33giây, lô tiếp theo timeout90.12giây; dừng trước packet sau.
- `py .../semantic-retry3-v3/review.py pilot`: thử lại đúng một lần với3đoạn, PASS16.05giây; không mở batch tiếp.
- `py .../semantic-smaller-v2/verify.py`:10fact/6đoạn hợp lệ; ghi đúng lỗi wire/missing response của lô timeout.
- `py .../semantic-retry3-v3/verify.py`:3fact/3đoạn hợp lệ,0lỗi receipt.
- `py .../finalize.py`: dựng lại ledger đầy đủ613/555 và manifest hash cả request/raw/wire; không sửa artifact lịch sử.

Bài học: một pilot6đoạn PASS chưa bảo đảm batch6đoạn tiếp theo đáp ứng90giây. Timeout là giới hạn latency quan sát được, không chứng minh quota; giữ khóa rõ từng ID thay vì gọi hoàn tất ngữ nghĩa. Hành động bị khóa: denominator coverage và TRAIN; cần revision kiểm chứng mới trước khi mở.

## Kiểm gate có thực thi

Đã gọi helper `tools.data.question_pool_admission_guard` trên ledger thật: `inspect_unit` nhận đúng 13 fact đã được duyệt; `require_unit` chặn cả 613 fact (600 chưa duyệt và 13 chưa có admission độc lập). `SourceGate.require` chặn đủ 40 ID × 5 vai trò = 200 trường hợp (train/validation/test/negative/admission). Kết quả ở `admission-enforcement-check.json`; đây là kiểm trực tiếp helper bằng dữ liệu thật, không chỉ đọc cờ JSON.
