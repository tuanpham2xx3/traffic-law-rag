# Bộ nguồn pháp luật thống nhất 37 file

## Yêu cầu và phạm vi

Người dùng yêu cầu gom hai bộ nguồn thành một bộ, thiết lập quan hệ sửa đổi/bổ sung/thay thế/bãi bỏ và rà, diễn giải bảng để sau này tạo dữ liệu train không hiểu sai số liệu. Phạm vi là37 Markdown/33 văn bản:19 file corpus cũ và18 file edition bổ sung v3. Quyền tiếp tục tự quyết các bước thông thường đã có trong hội thoại và AGENTS.md; không chờ duyệt lại từng bước. Codex xử lý, provider calls0.

## Cấu trúc được chọn

Tạo edition mới `data/laws/unified37/v1/`, giữ37 bản nguồn riêng trong cùng thư mục `sources/markdown`, PDF trong `sources/pdfs`, và `documents.jsonl` nối về33 văn bản. Manifest khóa hash từng tệp nguồn. Bản cũ bất biến. Các số trang luôn có file-part đi kèm; không cộng trang giữa các part khi chưa có mapping đã xác minh.

Lựa chọn này tái sử dụng text đã duyệt và giữ đối chiếu trực quan. Ghép toàn bộ thành một file chỉ phù hợp làm bản đọc tổng hợp, không phù hợp làm nguồn canonical vì dễ mất edition/trang. Tạo corpus hiện hành đã hợp nhất đòi hỏi gate hiệu lực riêng, nên không được suy ra từ việc gom file.

## Quan hệ

Nhập các legal-effect edges đã có cùng quote, locator, trang, nguồn/hash và lịch sử disposition; chuẩn hóa alias của33 văn bản nhưng giữ alias gốc. Target ngoài bộ nguồn được đánh dấu external/unresolved, không bịa text. Liên kết trích dẫn và nhóm chống leakage là lớp riêng với legal-effect edges. Quan hệ có thể được dùng để tìm ngữ cảnh và chia nhóm; không tự biến `verified_scope` hoặc user approval thành chứng nhận luật hiện hành. Quyết định NĐ236 giữ nguyên PDF+TVPL và d/đ NĐ151 đã chốt phải được giữ.

## Bảng

Mỗi bảng có tableID, doc/part, hash source, trang, caption, header nhiều tầng nếu xác minh được, raw rows/cells và chú thích. Phân loại bảng số liệu/quy phạm, danh mục, biểu mẫu và false-table. Mỗi giá trị phải đi kèm nhãn hàng/cột, đơn vị có chứng cứ, đối tượng và điều kiện/chú thích. Không xuất con số đứng một mình. Không hiểu ô trống là0, tự truyền ô gộp, sửa đơn vị hoặc gắn caption từ bảng kế tiếp.

Giữ diễn giải cũ như chứng cứ kế thừa với nguồn thật. Tách `inherited_review` khỏi `current_source_binding_verified` và `semantic_admitted`. Bảng thiếu header/unit/context phải có disposition rõ và bị chặn khỏi lớp semantic đủ điều kiện; không xóa raw. Biểu mẫu chỉ mô tả mục đích/trường cần điền, không bịa số liệu người điền. Một bản HTML chung hiển thị bảng và diễn giải cùng PDF, ưu tiên các risk cao; các approval phụ lục cũ không bị hỏi lại.

## Điều kiện nghiệm thu

Nguồn:37/37 Markdown và PDF có hash đúng;33 instrument IDs; không thay bytes nguồn. Mọi quan hệ/bảng đều có provenance và disposition, mọi bản semantic admitted có đủ hàng/cột/đơn vị/phạm vi. Có test bắt nhầm target/alias, đơn vị mất, header trùng, ô trống, part-page và thay hash nguồn. Báo riêng inventory, semantic admitted và review-blocked; không tuyên bố TRAIN-ready chỉ vì gom xong.

Kết thúc PASS nếu bộ thống nhất và toàn bộ gate bắt buộc đạt. Nếu còn số liệu/ô gộp không thể xác minh bằng nguồn local, emit `STOP_NOT_MET_TABLE_OR_RELATION_BINDING`, đóng gói phần đủ căn cứ và hàng chờ high-risk có PDF/trang cụ thể; không promote phần chưa rõ. Sau cùng commit tooling, plan và báo cáo có kiểm chứng; binary PDF local có thể giữ ngoài Git nhưng phải có inventory/hash.
