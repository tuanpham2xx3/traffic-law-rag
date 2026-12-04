# Ghi chú phương pháp nghiệm thu cho đồ án

Đây là ghi chép nghiên cứu đang thực hiện, không phải chứng nhận hệ thống đã đạt.
Nguồn số liệu: `reports/final-acceptance/`, protocol và manifest từng run.

## Vì sao tách các tầng đánh giá?

| Tầng | Câu hỏi đánh giá | Không được suy ra |
| --- | --- | --- |
| Truy hồi | Điều luật cần thiết có trong pool/Top-K không? | Câu trả lời đúng |
| Support | Các khẳng định đã viết có đúng nguồn, chủ thể, điều kiện không? | Đã trả lời đủ các ý |
| Completeness | Những ý user yêu cầu đã được đáp ứng hoặc nêu rõ phần thiếu chưa? | Mọi claim đều đúng luật |
| Citation | Trích dẫn đúng đơn vị luật, đủ nguồn cho từng ý, mở đúng PDF/trang? | Exact quote tự chứng minh suy luận |
| Vận hành | Context, ownership, timeout, UI và tải có ổn không? | Chất lượng pháp lý đạt |

Ví dụ: câu trả lời nêu đúng số câu thi, điểm đạt và ngoại lệ nhưng bỏ thời gian
làm bài có thể **đúng nguồn nhưng chưa đủ ý**. Đánh đồng hai lỗi này làm bot từ
chối quá mức và khiến số đo khó diễn giải. Policy mới chỉ sửa sự phân loại này;
không cho phép bỏ điều kiện pháp lý khiến khẳng định sai.

## Thiết kế thí nghiệm hiện tại

- E0 đóng băng input/code/protocol, lưu cả sai số và lỗi provider trong mẫu số.
- E1 dùng bộ nhỏ để kiểm tra contract, số/đơn vị/quan hệ và việc bỏ sót ý.
- E2 bộ 80 draft thuộc 40 câu hỏi ghép cặp:40 đầy đủ,32 sai có kiểm soát,
  tám đúng nguồn nhưng thiếu ý. Các bản dương thường gần nguyên văn nguồn;
  vì vậy điểm80/80 **không phải độ chính xác trên ngôn ngữ tự nhiên**.
- Bộ novel20 cũ được chạy regression riêng, không gộp để tăng mẫu số độc lập.
- Benchmark truy hồi mới dùng corpus/model thực ở Daytona; truy vấn nguyên văn
  đơn lượt không tương đương toàn bộ production planner/multi-aspect flow.
- Benchmark90 câu sinh mới phải dùng nguồn do retriever trả về, không lấy
  Gold target làm source pack. Gold chỉ xuất hiện trong scoring sau khi freeze.

Các bộ này là development/regression đã từng được xem, không gọi là unseen test.
Khoảng tin cậy nếu tính phải bootstrap theo câu hỏi/journey, không theo hai draft
ghép cặp. Phải ghi rõ các kiểm tra semantic vẫn là nhận xét AI/advisory.

## Bài học về phép đo và chi phí

Một điều luật có thể bị chia thành nhiều chunk. Nếu nDCG cộng gain nhiều lần cho
cùng legal unit nhưng ideal DCG chỉ tính một lần thì điểm bị phồng. Bản sửa chỉ
cho lần xuất hiện đầu tiên nhận gain và giữ nguyên vị trí xếp hạng; không dedup
rồi đẩy thứ hạng lên. Số lịch sử cần rescore trước khi so trực tiếp.

Chia draft bằng code giữ toàn bộ ký tự giúp tránh gọi model chỉ để cắt đoạn.
Đây **không phải semantic claim extraction**: actor/action/condition chưa biết
vẫn là unknown, source reviewer phải kiểm tra toàn bộ nội dung.

Usage lưu input/output/thought/cached/total từng lần gọi. Provider đang báo total
không bằng tổng các thành phần; giữ cả hai, không quy đổi thành tiền hoặc %quota
nếu chưa có cơ chế tính được xác minh. P95 từng call không phải P95 chatbot.

## Những kết luận không được viết vào báo cáo

- “Sạch100%”, “xử lý tất cả tình huống” hoặc “80/80 tức legal accuracy100%”.
- “Unit tests pass tức chatbot trả lời đúng”.
- “Viewer20 citation đạt tức mọi PDF trong corpus đều được nối đúng”.
- “AI verifier pass nên có thể bỏ hard guard”.
- “Hệ thống biết luật hiện hành mọi ngày” khi validity timeline chưa đầy đủ.

Trước khi chốt báo cáo cần có full90 chất lượng, đủ ý/citation,20journeys và load
trên cùng release. Nếu gate không đạt, báo cáo vẫn có giá trị nghiên cứu khi
trình bày rõ số đo, hướng thất bại, giới hạn và lý do giữ fallback; không hạ target.
