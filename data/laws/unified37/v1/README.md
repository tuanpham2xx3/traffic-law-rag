# Bộ nguồn thống nhất37 file /33 văn bản

Đường dẫn edition: `C:/PROJECT/GP/data/laws/unified37/v1/`.

- `sources/markdown/`:37 bản Markdown giữ nguyên bytes nguồn.
- `sources/pdfs/`:37 PDF nguồn, đặt tên theo SHA256; registry nối tên dễ đọc với đúng PDF.
- `sources.jsonl`, `documents.jsonl`, `source-manifest.json`: danh tính file/part,33 văn bản, đường dẫn gốc và hash.
- `relationships/`:533 quan hệ pháp lý lịch sử, khai báo metadata và phát hiện trích dẫn riêng. `current-bindings-v1/` nối363 quote nguồn duy nhất; đây chưa phải hợp nhất luật hiện hành.
- `tables/`:328 khối bảng ứng viên từ quét37 file; không coi328 là tổng bảng logic PDF. Bản gốc có thể tách bảng sang sidecar.
- `semantic/`: diễn giải nháp, facts kế thừa đã nối nguồn và overlay đã kiểm ảnh.557 facts kế thừa dùng tương đối theo nguồn +26 giá trị TT155 kiểm ảnh mới =583 đơn vị. Các đơn vị này chưa được admission TRAIN.
- `review-v4/index.html`: giao diện hiện tại, ba cột text nguồn–diễn giải–PDF; các bản review cũ giữ để truy vết.

Mở giao diện: `http://127.0.0.1:5513/review-v4/index.html` khi server local đang chạy. Khởi động lại:

```powershell
py -3.12 -m http.server 5513 --bind 127.0.0.1 --directory C:/PROJECT/GP/data/laws/unified37/v1
```

## Phạm vi và phần còn khóa

Gate gom nguồn: PASS. Gate toàn bộ bảng/quan hệ: `STOP_NOT_MET_TABLE_OR_RELATION_BINDING`.

25 fact bảng kế thừa còn khóa:18 TT47 thiếu chứng cứ identity PDF lịch sử,6 TT13P2 ngoài phạm vi37,1 số tiền Biểu4 VBHN08 trang10 ảnh hỏng. Không suy giá trị từ edition khác.1.978 diễn giải bảng nháp vẫn là nháp; chỉ lớp có chứng cứ rõ mới dùng theo nguồn.133 khối phát hiện có dấu hiệu biểu mẫu; không tạo thông tin người điền hay coi ô trống là0.

170 quan hệ chưa nối được quote nguồn duy nhất:83 chưa khớp text edition,5 nhiều vị trí,82 có nguồn ngoài37. Có2 target locator chưa khớp do định dạng Markdown; chưa kết luận mâu thuẫn pháp lý. Những nguồn ngoài37 giữ node external; không bịa text.

Đơn vị giữa các edition được giữ đúng nguyên văn: đồng/xe, đồng/chiếc, đồng/thiết bị không tự đồng nhất. Mỗi số trong lớp semantic đi với tên bảng, đối tượng/hàng, cột, đơn vị hoặc loại mã, trang và chú thích. Ô gộp/chú thích được xử lý bằng chứng cụ thể, không tự forward-fill.

Báo cáo kiểm chứng: `reports/corpus-unification37-v1/final-summary-v3.json`; pin duyệt riêng ở `reviewed-artifact-pins.json`. Verifier chỉ đọc và kiểm hash/replay:

```powershell
py -3.12 -m tools.eval.verify_unified37
```

PDF và ảnh bằng chứng giữ local để tránh làm Git nặng; source manifest khóa từng bytes và đường dẫn gốc để tái tạo. Chưa chuyển corpus mới vào production, chưa tạo câu hỏi hay train trong đợt này. Giữ nguyên các nguồn và tập Gold/heldout đã khóa.
