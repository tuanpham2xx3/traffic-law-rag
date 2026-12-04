<!-- tc_page: 37 method: tesseract -->

Phụ lục VIII
CẤU TRÚC TRUYỀN DỮ LIỆU QUẢN LÝ DAT
(Ban hành kèm theo Thông tư số 17/2026/TT-BXD ngày 29 tháng 4 năm 2026 của Bộ trưởng Bộ Xây dựng)

1. Yêu cầu chung
| Thông số | Yêu cầu |
|---|---|
| Mô hình API | Theo chuẩn RESTful API (1), hỗ trợ kiểu dữ liệu JSON (2).<br>- Các hàm truyền dữ liệu có thể được bổ sung một số trường dữ liệu tuy nhiên không làm thay đổi các trường dữ liệu đã có.<br>- Khi có các cập nhật thì nhóm kỹ thuật trung tâm dữ liệu sẽ gửi mail thông tin về sự thay đổi + thời gian áp dụng đến từng Cơ sở đào tạo.<br>- Cơ sở đào tạo có trách nhiệm theo dõi, giám sát, bổ sung các cập nhật kịp thời. |
| Quy định | - Thông tin, dữ liệu cung cấp đảm bảo tuân thủ theo quy định tại QCVN105:2020/BGTVT<br>- Thông tin, dữ liệu cung cấp phải đảm bảo đầy đủ theo cấu trúc, định dạng do Cục Đường bộ Việt Nam công bố.<br>- Thông tin, dữ liệu cung cấp phải bảo đảm kịp thời, chính xác, đầy đủ, không được sửa chữa hoặc làm sai lệch dữ liệu trước, trong hoặc sau khi truyền dữ liệu.<br>- Cơ sở đào tạo có trách nhiệm lưu trữ dữ liệu quy định có thời gian 5 năm. Trong khoảng thời gian này máy chủ Cục Đường bộ Việt Nam có thể yêu cầu các dữ liệu trong khoảng thời gian trên. |
| Giao thức truyền | Giao thức kết nối https sử dụng chứng chỉ TLS (được quy định tại Tiêu chuẩn cơ sở TCCS 01:2020/CATTT) (3) |
| Định dạng dữ liệu gửi đi | Dữ liệu gửi lên server là định dạng JSON.<br>Thêm header: Content-Type: application/json |
| Định dạng dữ liệu nhận về | Để nhận về dữ liệu dạng JSON<br>Thêm header: Accept: application/json |
| Tiêu chuẩn dữ liệu | Hệ thống hỗ trợ dữ liệu chuẩn Unicode (UTF-8) (4) |
| Tiêu chuẩn thời gian | Sử dụng chuẩn UNIX time (Giờ UTC+7): Thời gian Unix được định nghĩa bằng số giây kể từ 00:00:00 theo giờ Phối hợp Quốc tế ngày 1 tháng 1 năm 1970, trừ đi giây nhuận. Tính đến giây. |
| Bảo mật | - Giao thức truyền sử dụng HTTPS<br>- Đăng nhập và phân quyền sử dụng JWT (5) |

<!-- tc_page: 38 method: tesseract -->

Thông số Yêu cầu
- Chỉ cấp phép truyền dữ liệu cho một số IP định trước trong yêu cầu kết nối của doanh nghiệp. Các IP không được đăng ký sẽ không kết nối được đến máy chủ nhận dữ liệu của Cục Đường bộ Việt
Nam
Độ trễ cho phép cho 2 phút
việc truyền dữ liệu
Kích thước tối đa của 512 KB
một ảnh Đây là kích thước tối đa của một ảnh mà máy chủ Cục Đường bộ
Việt Nam ghi nhận là một ảnh có kích thước hợp lệ.
Định dạng biển số xe Biển số đăng ký xe (biển kiểm soát xe): viết liền, không phân biệt chữ hoa, chữ thường, không có ký tự đặc biệt. Ví dụ: 30E00555;
Định dạng tọa độ Vị trí (Tọa độ) của xe: Decimal Degree, WGS84 (kinh độ, vĩ độ);
Đồng bộ thời gian Theo chuẩn NTP. CSĐT cần đồng bộ thời gian với máy chủ nhà cung cấp.
Dữ liệu trả về có định dạng chung như sau:
Tên trường Mô tả
Code Mã lỗi (Giá trị 0000 nếu request thành công)
Message Thông tin chi tiết về lỗi ( “Thành công” hoặc không có nếu request
thành công)
Data Dữ liệu trả về (Tùy thuộc vào từng API mà có các dữ liệu trả về khác nhau)
Extra Thông tin bổ sung (nếu có)
Exception Lỗi xảy ra (nếu có).CSĐT thường xuyên kiểm tra trường Exception
này để xem thông tin nguyên nhân gây lỗi, mã lỗi.
ExceptionMessage Mô tả chi tiết về Exception (Nếu có). CSĐT thường xuyên kiểm tra trường ExceptionMessage để xem nguyên nhân, cách khắc phục.
Lưu ý: Do cần thời gian kết nối và thời gian xử lý yêu cầu nên kết quả trả về có thể phải
chờ 1 khoảng thời gian (khuyến nghị để thời gian timeout khi gửi yêu cầu khoảng 10 phút)
Request
Internet API
Response
Web app Web
in Browser Server Database

<!-- tc_page: 39 method: pdfplumber -->

3

2. Yêu cầu đối với dữ liệu khi truyền
a. Bảo mật kênh truyền bằng HTTPS
- Các máy chủ của CSĐT tham gia quá trình truyền, máy chủ của Cục Đường bộ Việt Nam đều sử dụng HTTPS. Đây là yêu cầu tất yếu của các trang web hiện nay.
b. Bảo mật bằng IP
- Mỗi một cơ sở đào tạo phải đăng ký danh sách IP tại Việt Nam với Cục Đường bộ Việt
Nam. Các IP không được đăng ký sẽ không truyền được dữ liệu.
- Khi có sự thay đổi, bổ sung IP thì CSĐT phải thông báo cho Cục Đường bộ Việt Nam.
c. Bảo mật JWT
- Để đăng nhập và truyền dữ liệu được với máy chủ Cục Đường bộ Việt Nam phương thức bảo mật là JWT (JSON Web Token).
- Tham khảo: https://aita.gov.vn/ma-thong-bao-web-json-%E2%80%93-json-web-token-jwt
- "Ngoài yếu tố bảo mật về quyền riêng tư, JWT gần như an toàn tuyệt đối trong việc xác thực ủy quyền”
- Người dùng đăng nhập với tên đăng nhập và mật khẩu của tài khoản truyền dữ liệu qua hàm đăng nhập (hướng dẫn ở mục 2.5.1)
- Máy chủ sẽ nhận được yêu cầu của người dùng, đồng thời kiểm tra thông tin tên đăng nhập và mật khẩu.
- Máy chủ sau khi kiểm tra thông tin người dùng, nếu đúng sẽ trả một JWT về cho người dùng, nếu không quay lại bước 1.
- Người dùng sẽ sử dụng mã JWT để tiếp tục sử dụng cho các yêu cầu kế tiếp trên miền của máy chủ.
- Máy chủ sẽ không cần phải kiểm tra lại thông tin người dùng mà chỉ cần kiểm tra đúng
JWT đã được cấp từ đó tăng tốc độ sử dụng trên miền giảm thời gian truy vấn.
- Máy chủ trả phản hồi phù hợp cho người dùng.
3. Các bước của quá trình truyền dữ liệu
Bước 1: Gửi yêu cầu lấy token: Sở Xây dựng, cơ sở đào tạo (Sở XD, CSĐT) sử dụng cặp khóa (consumer_key và secret_key) do hệ thống đào tạo lái xe của Cục Đường bộ Việt Nam cung cấp, gửi yêu cầu lấy token để sử dụng các dịch vụ tiếp nhận dữ liệu.
Bước 2: Xác thực và tạo token: Hệ thống đào tạo lái xe của Cục Đường bộ Việt Nam tiến hành xác thực các cặp khóa và khởi tạo token cho phép Sở XD, CSĐT truy cập các dịch vụ được cấp phép.
Bước 3: Trả về token: Sau khi khởi tạo token, hệ thống đào tạo lái xe của Cục Đường bộ
Việt Nam tiến hành đóng gói và trả token cho Sở XD, CSĐT. Token này chỉ có giá trị sử dụng trong một phiên làm việc với một khoảng thời gian timeout nhất định do hệ thống đào tạo lái xe của Cục Đường bộ Việt Nam quy định.

<!-- tc_page: 40 method: tesseract -->

Bước 4: Đóng gói dữ liệu với token: Yêu cầu cập nhật dữ liệu được gửi tới hệ thống đào tạo lái xe của Cục Đường bộ Việt Nam cần có 2 thành phần: (1) Thông tin đầu vào nội dung dữ liệu; (2) Thông tin token.
Bước 5: Gửi yêu cầu cập nhật dữ liệu: Sở XD, CSĐT gửi yêu cầu hệ thống đào tạo lái xe của Cục Đường bộ Việt Nam.
Bước 6: Xác thực token và kiểm tra quyền truy cập: Hệ thống đào tạo lái xe của Cục Đường bộ Việt Nam tiến hành kiểm tra tính hợp lệ của token với dịch vụ được yêu cầu. Nếu Sở XD, CSĐT chưa đăng ký sử dụng dịch vụ đang được yêu cầu, hệ thống đào tạo lái xe của Cục Đường bộ Việt
Nam sẽ chặn quyền truy cập dịch vụ. Ngược lại, nếu Sở XD, CSĐT đã đăng ký sử dụng dịch vụ, hệ thống đào tạo lái xe của Cục Đường bộ Việt Nam tiếp tục thực hiện các bước tiếp theo.
Bước 7: Cập nhật dữ liệu: Hệ thống đào tạo lái xe của Cục Đường bộ Việt Nam xử lý dữ liệu theo yêu cầu của Sở XD, CSĐT.
Bước 8: Trả về kết quả xử lý dữ liệu: hệ thống đào tạo lái xe của Cục Đường bộ Việt Nam trả kết quả về Sở XD, CSĐT đã gửi yêu cầu cập nhật dữ liệu
Chú ý:
- Kiểm tra thời gian của máy chủ truyền dẫn với máy chủ của Cục Đường bộ Việt Nam để tránh trường hợp lệch thời gian.
- Kiểm tra định kỳ trạng thái truyền nhận/ bận / sẵn sàng của máy chủ để tránh trường hợp gây quá tải đường truyền.
- Trong quá trình truyền CSĐT định kì kiểm tra thông tin trạng thái hệ thống. Nếu hệ thống bận thì vui lòng chờ đến chu kì kiểm tra kế tiếp. Chỉ khi máy chủ trả về trạng thái sẵn sàng nhận dữ liệu thì CSĐT được phép truyền
- Có cơ chế giám sát việc truyền nhận, tránh truyền lặp lại dữ liệu số lượng lớn. Máy chủ
Cục Đường bộ Việt Nam có thể khóa tạm thời một user nếu thực hiện truyền sai quy định, truyền dữ liệu ảo, truyền dữ liệu quá lớn trong thời gian dài.
- Các kiểu dữ liệu sử dụng trong tài liệu
| Kiểu dữ liệu | Mô tả |
| an | Cho phép nhập kí tự số, chữ và ký tự đặc biệt |
| n | Cho phép nhập kí tự số |
| d | Cho phép nhập ngày, tháng, năm hoặc tháng, năm hoặc ngày, tháng hoặc năm |
| none | Không phải chỉ tiêu thông tin |
4. Đăng nhập và duy trì phiên truyền dữ liệu
a) Hàm đăng nhập
| Thông số | Mô tả |
| URL | api/v1/provider/login |
| Phương thức | POST |


<!-- tc_page: 41 method: tesseract -->

Mô tả
Yêu cầu khác
Dữ liệu đầu
vào
Dữ liệu trả về
API này cho phép các CSĐT lấy token của phiên đăng nhập. Token cung cấp quyền giao tiếp với hệ thống của Tổng cục ĐBVN
- Trong trường hợp đăng nhập thành công thì hệ thống sẽ trả về trường Token là giá trị mã bảo mật phiên hiện tại. Trong token sẽ chứa một vài thông tin liên quan đến thời hạn của token, CSĐT trích xuất lấy thông tin này và đăng nhập lại đề tạo token trong trường hợp cần thiết
- Trong trường hợp đăng nhập không thành công thì hệ thống trả về mã lỗi.
- Tham khảo thêm bảng mã trạng thái lỗi thực hiện lệnh.
- Hệ thống chỉ nhận thao tác sau khi đã đăng nhập thành công
Tên trường Kiểu dữ liệu Bắt buộc Mô tả
UserName an Có Tên người dùng
Password an Có Mật khẩu của người dùng
Tên trường Kiểu dữ liệu Bắt buộc Mô tả
Token an Có Mã token sử dụng để xác thực
JWT
b) Hàm đăng xuất
Thông số URL
Phương thức Mô tả
Yêu cầu khác
Header
Dữ liệu đầu vào
Dữ liệu trả về
Mô tả
api/v1/provider/logout
POST
API này cho phép đăng xuất một user khỏi hệ thống
- Tham khảo thêm bảng mã lỗi thực hiện lệnh.
Authorization Token (Được khởi tạo sau quá trình login)
Tên trường Kiểu dữ liệu Bắt buộc Mô tả
UserName an Có Tên đăng nhập người dùng
Tên trường Kiểu dữ liệu Bắt buộc Mô tả
Code n Có Trạng thái thực hiện lệnh
c) Hàm đổi mật khẩu
Thông số URL
Phương thức Mô tả
Header
Dữ liệu đầu
vào
Mô tả
api/v1/provider/changepassword
POST
API này cho phép đổi mật khẩu của một user trên hệ thống
Authorization Token (Được khởi tạo sau quá trình login)
Tên trường Kiểu dữ liệu Bắt buộc Mô tả
UserName an Có Tên đăng nhập người dùng
Password an Có Mật khẩu của người dùng

<!-- tc_page: 42 method: tesseract -->

NewPassword an Có Mật khẩu mới
Dữ liệu trả về Tên trường Kiểu dữ liệu Bắt buộc Mô tả
Code an Có Trạng thái thực hiện lệnh
d) Kiểm tra thời gian máy chủ
Thông số Mô tả
URL api/v1/server/getcurrenttime
Phương thức POST
Mô tả API này cho phép lấy thông tin thời gian hiện tại của máy chủ
Yêu cầu khác Yêu cầu máy chủ truyền dữ liệu đồng bộ thời gian bằng giao thức NTP theo
thời gian của máy chủ
Header Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả
Content-Type an Có = application/json
Authorization Token an Có Mã token
- Được khởi tạo sau quá trình login
CenterID an 12 Có Sở Xây dựng
<!-- source_pdf_pages: 65-66; inherited six-column input header; source group explicitly repeated -->
<!-- tc_page: 66 method: derivative_source_grid -->
| Nhóm dữ liệu | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
|---|---|---|---|---|---|
| Dữ liệu đầu vào | VerifyType | an | 2 | Có | Loại đối soát. Định dạng Mã. Các giá trị: I. Tạo lập dữ liệu; U. Cập nhật dữ liệu |
| Dữ liệu đầu vào | Verify | array | | | Thông tin phiên học |
| Dữ liệu đầu vào | StudentId | an | 50 | Không | Mã học viên |
| Dữ liệu đầu vào | SessionGuid | an | 50 | Không | Mã phiên học |
| Dữ liệu đầu vào | StartTime | an | 20 | Có | Thời gian truyền dữ liệu từ. Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| Dữ liệu đầu vào | EndTime | an | 20 | Có | Thời gian truyền dữ liệu đến. Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |

| Dữ liệu trả về | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Mô tả |
| | VerifyType | an | 2 | Loại đối soát
Định dạng Mã
Các giá trị:
I. Tạo lập dữ liệu
U. Cập nhật dữ liệu
D. Xóa dữ liệu |
| | Time | an | 20 | Thời gian nhận dữ liệu
Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| | CenterID | an | 12 | Mã cơ sở đào tạo |
| | SessionGuid | an | 50 | Mã phiên học |
| | TutorId | an | 50 | Mã giáo viên |
| | StudentId | an | 50 | Mã học viên |
| | VehiclePlate | an | 20 | Biển số xe |
| | ImeiDat | an | 20 | Số imei thiết bị DAT |


<!-- tc_page: 67 method: tesseract -->

SerialDat an 20 Số serial thiết bị DAT
StartTime an 20 Thời gian bắt đầu phiên học
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
EndTime an 20 Thời gian kết thúc phiên học
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
ProviderReceiveTime an 20 Thời gian máy chủ NCC, CSĐT nhận được dữ liệu cuối cùng của phiên học từ thiết bị giám sát trên xe tập lái
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
StudentLoginData object Thông tin đăng nhập của học viên
Time an 20 Thời gian thực hiện thao tác
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
Latitude n 11,8 Vĩ độ
- Theo chuẩn WGS84
Longitude n 11,8 Kinh độ
- Theo chuẩn WGS84
PositionData array Danh sách các điểm lộ trình trong phiên học (30s ghi nhận 1 lần)
Time an 20 Thời gian ghi nhận vị trí
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
Latitude n 11,8 Vĩ độ
- Theo chuẩn WGS84
Longitude n 11,8 Kinh độ
- Theo chuẩn WGS84
Speed n 20,6 Vận tốc tại thời điểm ghi nhận
StudentLogoutData object Thông tin đăng xuất của học viên
Time an 20 Thời gian thực hiện thao tác

<!-- tc_page: 68 method: tesseract -->

- Định dạng: yyyy-MM-dd’T’HH:mm:ss’Z’
Latitude n 11,8 Vĩ độ
- Theo chuẩn WGS84
Longitude n 11,8 Kinh độ
- Theo chuẩn WGS84
TotalDistance n 20,6 Tổng quãng đường di chuyển
- Đơn vị mét (m)
TotalTime n 20,6 Tổng thời gian đào tạo trên xe
- Đơn vị giây (s)
8. Danh sách các lỗi được trả về và nguyên nhân
Mã | Mô tả
0000 | Thành công
2 | Ảnh không hợp lệ.
Một số trường hợp ảnh không hợp lệ:
- Bỏ trống
- Không đúng định dạng ảnh (Hiện tại chỉ hỗ trợ JPEG, PNG)
- Ảnh bị hỏng: toàn màu đen, trắng, hoặc không nguyên vẹn dữ liệu.
3 | Kích thước ảnh không hợp lệ
- Kích thước < 10KB
- Kích thước > 512KB
4 | Biển số xe không hợp lệ (Theo chuẩn ví dụ 30A12345):
- Bỏ trống
- Chứa các ký tự đặc biệt
5 | Tọa độ không hợp lệ
- Bỏ trống
- Dữ liệu vị trí không khả dụng
- Vị trí nằm ngoài lãnh thổ Việt Nam
6 | Thời gian không hợp lệ (Định dạng UnixTime(1638523460), với DateTime thì theo chuẩn ISO 8601).
- Bỏ trống
- Dữ liệu không hợp lý (Lệch quá giờ hiện tại, ....)
7 | Dữ liệu học viên không hợp lệ
8 | Chưa đăng nhập hệ thống, mã Token sai


<!-- tc_page: 69 method: tesseract -->

33
9	Token hết hạn
10	Dữ liệu giảng viên không hợp lệ
11	Id không hợp lệ (áp dụng cho mã trung tâm, mã thiết bị DAT, mã
tỉnh, mã Cơ sở đào tạo...)
400	Mục đích bản tin - []: [] không hợp lệ
- Nếu Mục đích bản tin trên header không đúng)
400	Dữ liệu đầu vào không đúng
401	Yêu cầu chưa được chứng thực
403	Không có quyền truy cập
404	Không tìm thấy dữ liệu
409	Dữ liệu đã tồn tại
429	Quá nhiều yêu cầu
500	Hệ thống xảy ra lỗi khi xử lý yêu cầu
B-0001	Tên người dùng [%s] không tồn tại hoặc đã bị khóa trên hệ thống
B-0002	Sai thông tin mật khẩu
B-0003	Tên người dùng [%s] không khớp với tên người dùng trong Token
B-0004	Mật khẩu phải có độ dài từ 6 - 20 kí tự, chứa ít nhất 1 kí tự chữ
thường, chữ in hoa, chữ số, kí tự đặc biệt
B-0005	Mật khẩu mới không được trùng với mật khẩu cũ
B-0006	[]: [] không thuộc danh mục
B-0007	[]: [] bị trùng
B-0011	[]: [] đã được truyền lên
- Nếu dữ liệu đã được truyền lên hoặc chưa tồn tại
B-0013	[]:[] đã hết hạn giấy phép
- Nếu giấy phép đã hết hạn
B-0018	Thời gian đối soát dữ liệu không được lớn hơn %[] ngày
B-0019	Mã đơn vị cung cấp thiết bị/ Model]: [/ ] không đúng hoặc đã hết
hiệu lực
C-0001	[]: [] không được để trống
C-0002	[]: [] kích thước phải nằm trong khoảng từ [] đến [] ký tự
C-0003	[]: [] không đúng định dạng
C-0004	[]: [] Không được nhập ngày trong quá khứ
C-0005	[]: [] không được nhập ngày trong tương lai
C-0007	[]: [] không được tìm thấy trên bản đồ
C-0009	Chất lượng ảnh không đúng quy định
C-0010	Kích thước ảnh không hợp lệ
- Nếu ảnh không đúng size quy định


<!-- tc_page: 70 method: tesseract -->

34

B-00-0000-0010	Mật khẩu cũ không chính xác
C-00-COCH-0000	Đăng nhập thành công
C-00-COCH-0001	Đăng xuất thành công
C-00-COCH-0002	Đổi mật khẩu thành công. Vui lòng đăng nhập lại để sử dụng hệ thống!
C-00-COCH-0033	[]: [] không được chứa kí tự khác số
C-00-COCH-0036	[]: [] nằm ngoài lãnh thổ Việt Nam
C-00-COCH-0039	90% số lần xác thực ảnh học viên trong phiên học không đúng
C-00-COCH-0041	Ảnh không khớp với mã kiểm tra
C-00-COCH-0042	[]: [] không hợp lệ
	- Nếu dữ liệu không hợp lệ
C-00-COCH-0043	Mã cơ sở đào tạo: [] truyền lên không đúng với tài khoản Mã cơ sở đào tạo: []
C-00-COCH-0045	[]: [] không hợp lệ với Cơ sở đào tạo: [] đang truyền dữ liệu


