# Coverage expansion — ledger

Plan: reports/reranker-ready-20261025/COVERAGE_EXPANSION_PLAN.md

2026-10-26: người dùng duyệt mốc550 trước,800 để sau khi có đánh giá. Bắt đầu P0, chưa gọi author/sinh câu. Base378 và split124/21/21 bất biến. Full corpus5612:1319 chunk thuộc train families,458 thuộc validation/test,3835 ngoài nhóm train hoặc Gold/unassigned. Inventory cấu trúc không phải qualification ngữ nghĩa.

Phân công: subagent coverage_inventory_impl sở hữu source inventory/tests, không API; main sở hữu điều phối/budget/atom worker và tích hợp. Không dùng GeminiAistudio keypool; worker qua9router/Antigravity, modelrequested ag/gemini-3.8-flash-high đã dùng nhánh audit trước.

P0 structural PASS:5612dispositions,1131unique trainpending,328legacy canonical (6aliasgộp),279used+852unused; semanticqualified vẫn0. 7inventory+3safety tests PASS. ProbeGemini23.84s PASS. Đang chạy coverage_atoms TierA328nguồn; fullruntime vs preview384 có ghi rõ, không coi preview là actualquery. B803nguồn rộng hơn chưa kiểm nghĩa, phải báo pending. Tăng coverage dựa atom mới chứ không phải334nguồn cũ hay số câu.

Phân công bổ sung: subagent coverage_generation_impl tạo author/judge CLI/tests, chưa API; main sẽ chạy sau P0. Chốt điều kiện dừng mới:550mẫu đạt thì khóa `PASS_TARGET550`, báo backlog còn thiếu, không claim phủ toàncorpuskhiTầngB/moreatoms chưa rà.

Resume 2026-10-26: process ID cũ không còn; artifact có42 extracts/0 reviews, không coi process mất là provider hết quota. Tiếp tục bằng `py -X utf8 -m tools.data.coverage_atoms`, kiểm raw/receipt/prompt/packet42 PASS; đến checkpoint kế tiếp60/328 extracts. Chưa tạo câu hỏi mới. Đã sửa validator: bool không được làm atom index, accepted phải bool thật, consensus extractor+judge về context, cache khóa model hiện hành và full schema, request cache bắt buộc receipt, đếm lỗi provider liên tiếp qua restart. Process đang chạy được nạp trước một số fix: bắt buộc chạy lại audit/resume bằng code mới trước P1, không dùng export cũ trực tiếp.

Kiểm thử tích hợp đầu lượt:73 test PASS (46 validator cũ +27 mới tại thời điểm chạy); sau bổ sung guard,14 test atom/safety/slot PASS. Đây là kiểm thử code, không phải số mẫu được duyệt hay Recall/MRR. Source inventory, source text, split và base378 giữ nguyên. Subagent bổ sung negative stage, slot planner, final audit và semantic edition review; không API ngoài main đang chạy atom worker, concurrency tối đa2.

Review độc lập tiếp theo phát hiện3 cửa cần khóa trước freeze: bắt buộc final semantic artifact thay vì references tùy chọn; kiểm lại derived atoms từ raw/consensus thay vì tin qualified; xác minh hash split/registry trong source-summary. Main đã thêm `coverage_atoms.audit_artifacts`, giao sửa audit+regression cho worker sở hữu file. Không phát hiện heldout đã nhập train; đây là lỗ hổng gate, chưa phải kết luận dữ liệu đã sai. Metadata subtopic/threshold/unit/polarity/action/outcome chưa được trích thành trường riêng; phải báo unavailable, không suy đoán hay claim đã đo đầy đủ các trục này. Conditions/exceptions có trong atom và cần vào bảng coverage.

Checkpoint kiểm thử:46 validator nền +51 test campaign =97 test hiện có (đã chạy riêng46 và51; cần full rerun sau fix cuối). Base audit `py -X utf8 -m tools.data.audit_frozen_semantics` PASS378/1098,0 lỗi. Extraction102/328 tại01:08 giờAsia/Bangkok; chưa có câu mới được nhận. Usage chỉ báo reported tokens; receipt chưa có response vẫn tính request đã giữ chỗ, không coi0token thực tế.

Checkpoint tích hợp: `py -X utf8 -m unittest` với14 module nền/campaign:105/105 PASS. Gate regression chứng minh đủ550 ứng viên nhưng raw P0 sai vẫn chỉ giữ378 nền. Đã bổ sung audit bắt buộc semantic artifact, đối chiếu source-summary hashes/split/registry, dựng lại atom export từ raw;4 fixture atom kiểm export đúng/context veto/thiếu review/model sai đều PASS. Chưa có benchmark reranker mới.

Phát hiện tái lập qua Git:136/137 blob đã tracked của frozen-manifest khác byte hash local do normalize CRLF→LF. Sửa `.gitattributes` chỉ cho2 thư mục audit/campaign, restage đúng byte bằng `git add --renormalize`; đối chiếu137 staged blob:0 lệch SHA256. `git diff --cached --ignore-space-at-eol --numstat` cho baseline rỗng: không thay nội dung/nhãn. Chi tiết `git-byte-audit.json`. Điều này sửa khả năng clone/tái lập, không thay bộ378/1098.

Commit checkpoint `5242275a`: pipeline/gates, structural inventory và bảo toàn byte baseline. Sau đó tách shared atom engine với artifact_root/raw_root rõ ràng; fixture TierB resume không gọi lại API và không ghi đè TierA PASS. TierB prepare chỉ mở khi P0 raw audit đạt và capacity slot thiếu172 hoặc final audit hợp lệ thiếu550; chọn nguồn chưa dùng theo luân phiên nhóm, giữ budget chung. Merger A+B kiểm từng scope/raw, không ghi đè A, chặn scope đang dở, lưu union riêng. Chưa mở TierB thực tế; chỉ chuẩn bị nhánh dự phòng.

Full suite16 module:122/122 PASS sau tích hợp TierB/merger và guard. Extraction312/328 tại checkpoint; API đang tiếp tục. Khi hoàn tất worker cũ phải chạy lại `py -X utf8 -m tools.data.coverage_atoms` với code mới để xác minh cache và xuất source dispositions, rồi gọi `audit_artifacts`. Không lấy provisional atom count làm accepted query count. Nếu cần gộpTierB trước author, archive planningA chưa chạy sang planning-v1 (giữ nguyên bằng chứng) rồi lập P1 mới trên union; không thay slot đã có author/judge.
