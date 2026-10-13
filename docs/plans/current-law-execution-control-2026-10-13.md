# Điều phối thực hiện current-law đến điểm kết thúc

Ngày kiểm tra: 2026-10-13. Người quản lý: `plan_manager`; người thực hiện và tích hợp: root. Đây là bảng điều phối duy nhất cho phần còn lại; yêu cầu pháp lý và ngưỡng nghiệm thu kế thừa `current-law-coverage-and-promotion-2026-10-13.md`. `reports/current-law-v1/PROGRESS.md` là nhật ký bằng chứng, không phải một kế hoạch cạnh tranh.

## Trạng thái đã đối soát

- G0 đã có checkpoint PASS; G1/G2 có inventory và 222 source-relative observations. G3 chưa có certificate; G4–G7 chưa chạy.
- Package TT30 có 2 witness, hash `8fcf5261b3c81c6d302b55cd73504b1eaebf355253dffe4589c2e97e1a4ca436`; mapping hash phải đọc bằng `Get-FileHash` trước mọi thao tác, không chép tay từ summary.
- Article31 là witness hoàn chỉnh theo review; Article32 là prefix, không đại diện toàn bộ 32(2)(b). Package và mapping đều chưa admission.
- Đọc JSON UTF-8 thực tế bằng Python cho thấy cả hai title đúng `Thông tư 30/2026/TT-BXD - supplemental source witness`. Ghi chú mojibake trong review/readiness là nghi vấn hiển thị chưa được chứng minh; không sửa bytes package chỉ để làm theo ghi chú cũ.
- `full-regression-tt30-bound-nd89.log` kết thúc `4129 passed, 5 subtests passed in 297.62s`. Đây là kết quả tại thời điểm log; không tự bao phủ mọi thay đổi tiếp theo.
- 22 test adapter/integration đã được ghi nhận, nhưng các tên test hiện tại không chứng minh riêng 8 boundary TT30 đã thực thi qua production adapter. Phải map test→requirement trước khi tính gate.
- Assessment G3 có 5 mục OPEN; TT73 đã có review riêng, TT42/generic và higher-level đã có evidence hữu hạn. OPEN trong assessment cũ không tự chứng minh còn thiếu tất cả công việc đó.

## Phạm vi khóa và quy tắc chứng cứ

Một witness đúng PDF/trang/hash chỉ cho phép kết luận theo nguồn. `current-law` cần thêm chain đóng đến 2026-10-13, exact target và certificate độc lập. Code test xanh không chứng nhận pháp luật hiện hành.

Ưu tiên hoàn tất một dossier hữu hạn cho TT30 Article31. Giữ nguyên trạng thái unknown của các scope chưa đóng. Không mở rộng tra cứu mọi văn bản vô hạn để chứng minh một mệnh đề phủ định phổ quát. TT74 chỉ là exact-symbol search gap; chưa có chứng cứ rằng văn bản đó tồn tại hoặc ảnh hưởng Article31. Không suy ra thiếu văn bản từ tính liên tục của số hiệu. Chỉ coi TT74 là blocker thực nếu tìm được nguồn chính thức hoặc cross-reference tạo quan hệ liên quan; nếu không, reviewer đánh giá giới hạn search coverage trong dossier.

## Bảng tuần tự

| ID / dependency | Owner | Việc cần làm và artifact | PASS / nhánh FAIL | Bước mở tiếp |
| --- | --- | --- | --- | --- |
| C1 / hiện tại | root + reviewer | Đối chiếu bytes UTF-8, hash package/mapping, PDF và review. Tạo `tt30-evidence-reconciliation.json` nêu stale finding và exact evidence. | PASS nếu hash/text/title thực đúng; chỉ sửa finding stale. Nếu lỗi bytes thật, sửa builder, regenerate package, review độc lập rồi mapping; giữ bản reject. | C2 |
| C2 / C1 | root + reviewer | Lập bảng 5 missing-proof item→artifact/page/hash→accepted scope. Đọc đúng review TT73, TT42/generic, TT45, higher-level và ND89. Khóa danh sách remaining candidates hữu hạn trong `tt30-g3-proof-reconciliation.json`. | PASS khi mỗi item là SATISFIED, NOT_APPLICABLE với lý do nguồn, hoặc OPEN có exact source/provision và hành động. Không chuyển OPEN thành PASS từ title/search silence. | C3 và C4 |
| C2.1 / C1 | root + reviewer | Integrity review trước admission: ràng buộc từng mapping với `chunk_id`, `content_hash`, `source_sha256`, physical page và finding tương ứng trong independent review; kiểm tra package hash và review hash. Tạo `tt30-mapping-integrity-review.json`. | PASS chỉ khi mapping không thể trỏ đúng ID nhưng sai nội dung/hash/trang. Nếu builder/validator thiếu ràng buộc: `FAIL_MAPPING_INTEGRITY`, sửa và chạy lại một vòng; chưa pin corpus. | C3/C4 sau PASS |
| C3 / C2 | source worker + reviewer | Một lượt tra cứu bổ sung theo danh sách C2: exact TT74 trên VBPL/issuer/Gazette; body/commencement/transition của candidate thực sự liên quan; publication lag/cutoff được ghi rõ. Artifact `tt30-scoped-coverage-dossier.json` chứa query/date/page/hash, candidate disposition, unresolved scope. | PASS khi reviewer chấp nhận bounded search coverage cho Article31 và không unresolved relation ảnh hưởng scope. Sau lượt chính + một lượt nguồn thay thế vẫn thiếu chứng cứ thì SOURCE_OPEN; tiếp tục C4/C5 để hoàn thiện phần kiểm chứng được, không tìm vô hạn. | C4/C5 |
| C4 / C1–C2 | runtime worker + root | Map 8 boundary requirement trong assessment/closure review sang test ID và thực thi qua production adapter composition: trước/đúng mốc, expiry, thiếu fact, sai loại giấy, adverse condition, thiếu/mismatch source, follow-up không thừa hưởng assurance. `tt30-production-boundary-matrix.json` ghi input/output/trace/test. | PASS tất cả requirement có execution evidence, wrong-accept=0, no individual-validity assurance, citation đúng. Test nguồn/offline thuần túy không đủ. FAIL→regression và sửa adapter hoặc giữ fallback unknown. | C5 |
| C5 / C1–C4 | reviewer độc lập + root | Reassessment mới `tt30-g3-scoped-certificate-assessment-v2.json`; bảo toàn assessment cũ. Quyết định có thể tạo certificate Article31 hay chỉ source-relative. | PASS_SCOPED nếu source coverage + mapping + boundaries đủ. SOURCE_OPEN hoặc conflict→`STOP_NOT_MET_SOURCE_COVERAGE`, exact blocker và locked next action. Đây là điểm kết thúc hợp lệ; G4–G7 NOT_RUN. | C6 nếu PASS |
| C6 / C5 PASS | root + corpus reviewer | Tạo candidate corpus/lineage release manifest và scoped certificate allowlist; kiểm tra Article32 prefix không admission toàn clause, TT30 source citations mở đúng trang35. Không đổi production pin trước release gate. | PASS candidate lookup/source binding/certificate cùng pin; FAIL→sửa packaging/mapping riêng. | C7 |
| C7 / C6 | Gold worker + reviewer | Gold60 current-applicability theo phân bố kế hoạch gốc, family split và review nguồn. Chỉ dùng allowlist đã closure; nếu không đủ scope tạo 60 câu đa dạng hợp lệ, ghi `STOP_NOT_MET_GOLD_SCOPE`, không nhân paraphrase để đủ số. Gold60 pass mới Gold100 holdout. | Ngưỡng cố định ở mục dưới; phân loại fail→retrieval/resolver/citation/source. | C8 nếu PASS |
| C8 / C7 | root | Local E2E, security, citation/PDF, dialogue, latency/RAM; shadow/canary live và rollback theo G5/G6. Artifact commands/logs/release manifest. | Đạt gate gốc và budget demo đã khóa. Live unavailable vì quyền/secret/quota→controlled stop có chứng cứ. | C9 |
| C9 / C8 | root + manager | Commit scoped, báo cáo metrics/nhãn phát hành/remaining unknown. | DONE_PASS chỉ khi mọi checkpoint bắt buộc cho nhãn đã đạt; DONE_STOP ghi các bước chưa chạy và nguyên nhân. | Kết thúc |

## Lệnh nghiệm thu hiện có

Lệnh dưới đây đã xác nhận tồn tại; các runner cho C3/C4/C7/C8 chưa khóa thì owner phải ghi actual command vào ledger trước chạy, không giả định CLI chưa có.

```powershell
Get-FileHash reports/current-law-v1/tt30-supplemental-witness-package.json,reports/current-law-v1/tt30-candidate-mapping.json -Algorithm SHA256
py -m tools.eval.validate_tt30_supplemental_package reports/current-law-v1/tt30-supplemental-witness-package.json
py -m pytest tests/test_tt30_supplemental_package.py tests/test_validate_tt30_supplemental_package.py tests/test_tt30_candidate_mapping.py -q
py -m pytest tests/test_temporal_runtime_adapter.py tests/test_temporal_runtime_integration.py -q
py tools/eval/validate_current_law_event_graph.py reports/current-law-v1/event-graph-partial-v1.json
```

Chỉ khi package đổi bytes và review mới đã hoàn thành mới regenerate mapping:

```powershell
py -m tools.eval.build_tt30_candidate_mapping reports/current-law-v1/tt30-supplemental-witness-package.json reports/current-law-v1/tt30-supplemental-independent-review.json reports/current-law-v1/tt30-candidate-mapping.json
```

## Ngưỡng, giới hạn thử và điểm ngừng

- Gold: 100% nguồn reviewed, wrong-active=0, status accuracy≥95%, citation chain coverage=100%, unknown precision=100%, exact required witness Recall@20≥95%, all-required-witness hit≥90%, MRR@10≥0.80, nDCG@10≥0.85, unsupported legal claim=0. Denominator/split/pin phải cố định trước benchmark.
- Mỗi defect triển khai: chẩn đoán→regression→sửa→rerun. Tối đa hai vòng cùng giả thuyết; không tăng threshold hoặc sửa Gold theo output. Sau hai vòng không cải thiện, tạo decision record và `STOP_NOT_MET` đúng gate. Không xem một failure thông thường là blocker ngay lượt đầu.
- Source investigation: một batch finite candidate + một lượt official alternative; hết batch phải reassess. Mở batch mới chỉ khi có citation/cross-reference mới với lý do phạm vi, không vì đoán số hiệu bị thiếu.
- Reviewer reject: giữ raw verdict, tối đa một repair theo G2 gốc; sai substantive target/date/quote phải loại hoặc cách ly scope.
- Chưa đủ scope Gold hoặc coverage là STOP của promotion. Có thể hoàn thiện artifacts/test trong phạm vi đã biết trước báo cáo STOP; không giả vờ chạy G4–G7 đã khóa.
- DONE_PASS: artifacts kiểm tra, gate bắt buộc đạt, change scoped commit, nhãn phát hành phù hợp. DONE_STOP: report exact source/provision/conflict, commands/hash/bằng chứng, completed checkpoints, các bước NOT_RUN và next action bị khóa; commit phần hoàn thành. Không dùng smoke PASS hay nguồn đúng để gọi production DONE.

## Nhật ký điều phối cần cập nhật tại mỗi checkpoint

Một dòng/checkpoint: timestamp, owner, dependency, command, input pin, output artifact/hash, denominator/metric, PASS/FAIL/SOURCE_OPEN, repair count, next action. Manager đọc output thực và quyết định nhánh; root tích hợp và test cuối. Chỉ sửa file trong scope, không stage blanket dirty tree. Không hỏi lại lựa chọn đã khóa.

Hành động kế tiếp: **C1 xác nhận lỗi encoding chỉ là display/stale assessment; sau đó C2 đối soát 5 proof items để khóa batch nguồn C3 và boundary C4.**
