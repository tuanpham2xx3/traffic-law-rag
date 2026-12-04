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
Dữ liệu đầu vào Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả
UserName an 100 Có Tên đăng nhập người dùng
Dữ liệu trả về Tên trường Kiểu dữ liệu Bắt buộc Mô tả
CurrentTime d 19 Có Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
Giờ hiện tại của server
đ) Kiểm tra trạng thái hệ thống
Thông số Mô tả
URL api/v1/server/getserverstatus
Phương thức POST

<!-- tc_page: 43 method: tesseract -->

7

Mô tả
API này cho phép lấy trạng thái hiện tại của hệ thống. Tùy trạng thái vận hành của hệ thống thì hàm này sẽ trả về trạng thái hệ thống có sẵn sàng tiếp nhận dữ liệu hay không.
Yêu cầu khác
- Danh sách các trạng thái hệ thống:
+ State = 1. Hệ thống hoạt động bình thường. Sẵn sàng tiếp nhận dữ liệu.
+ State = 2. Hệ thống đang bận. Vui lòng kiểm tra chu kì cập nhật tiếp theo
Header
Tên trường
Kiểu dữ liệu
Độ dài kí tự
Bắt buộc
Mô tả
Content-Type
an
Có
= application/json
Authorization Token
an
Có
- Được khởi tạo sau quá trình login
CenterID
an
12
Có
Dữ liệu đầu vào
Tên trường
Kiểu dữ liệu
Độ dài kí tự
Bắt buộc
Mô tả
UserName
an
12
Có
Tên đăng nhập
Dữ liệu trả về
Tên trường
Kiểu dữ liệu
Độ dài kí tự
Bắt buộc
Mô tả
State
n
1
Có
Trạng thái hiện tại của hệ thống
- Danh sách trạng thái:
+ 1. Hệ thống hoạt động bình thường. Sẵn sàng tiếp nhận dữ liệu.
+ 2. Hệ thống đang bận. Vui lòng kiểm tra chu kì cập nhật tiếp theo.
- Định dạng: Mã
StateMessage
an
255
Có
Thông báo về trạng thái hiện tại của hệ thống


<!-- tc_page: 44 method: tesseract -->

### Dữ liệu trả về — tiếp mô tả trường StateMessage từ trang PDF 43

- Danh sách trạng thái:
  - 1. Hệ thống hoạt động bình thường. Sẵn sàng tiếp nhận dữ liệu.
  - 2. Hệ thống đang bận. Vui lòng kiểm tra chu kì cập nhật tiếp theo.
- Định dạng: Tên

| Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
| --- | --- | --- | --- | --- |
| NextUpdateTime | an | 20 | Không | Thời gian có thông tin cập nhật mới.<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'<br>VD: 2022-01-01T00:00:00Z = ngày, giờ hiện tại của hệ thống |

### e) Phản hồi lỗi (nếu có)

Mô tả:

#### Header

| Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
| --- | --- | --- | --- | --- |
| Accept | | | Có | = application/ json |
| Authorization Token | an | 30 | Có | Mã token<br>- Được khởi tạo sau quá trình login |
| CenterID | an | 12 | Có | Mã cơ sở đào tạo |

#### Dữ liệu trả về

| Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
| --- | --- | --- | --- | --- |

<!-- Phần hàng dữ liệu của bảng tiếp ở trang PDF 45; không sao chép hàng ngoài trang này. -->

<!-- tc_page: 45 method: tesseract -->

Code	n	5	Có
Message	an	255	Có
State	n	1	Có
StateMessage	an	255	Có
NextUpdateTime	an	20	Có
Mã lỗi
- Trạng thái hiện tại của hệ thống
- Giá trị: các lỗi 400, 500, 401...
Thông tin chi tiết lỗi
- Nội dung tương ứng với Mã lỗi
Trạng thái hiện tại của hệ thống
- Định dạng: Mã
- Danh sách trạng thái:
+ 1. Hệ thống hoạt động bình thường. Sẵn sàng tiếp nhận dữ liệu.
+ 2. Hệ thống đang bận. Vui lòng kiểm tra chu kì cập nhật tiếp theo.
Thông báo về trạng thái hiện tại của hệ thống
- Định dạng: Tên
- Danh sách trạng thái:
+ 1. Hệ thống hoạt động bình thường. Sẵn sàng tiếp nhận dữ liệu.
+ 2. Hệ thống đang bận. Vui lòng kiểm tra chu kì cập nhật tiếp theo.
Thời gian có thông tin cập nhật mới
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'


<!-- tc_page: 46 method: tesseract -->

10

VD: 2022-01-01T00:00:00Z
= ngày, giờ hiện tại của hệ thống
Extra an 255 Không Thông tin bổ sung
Exception an 255 Không Lỗi xảy ra
ExceptionMessage an 500 Không Mô tả chi tiết lỗi
- Nguyên nhân, cách khắc phục
5. Các hàm truyền dữ liệu
a) Tiếp nhận thông tin học viên

Thông số Mô tả
URL https://api/v1/data/student
Phương thức POST
Mô tả API cho phép tạo mới thông tin học viên gửi lên máy chủ Cục Đường bộ Việt Nam phục vụ cho công tác hiển thị thông tin học viên
Yêu cầu khác - Máy chủ cơ sở đào tạo, Sở xây dựng có trách nhiệm lưu trữ dữ liệu thông tin của học viên.
- Yêu cầu Sở xây dựng đảm bảo thông tin Mã học viên - StudentID không trùng. Trường hợp trùng Mã học viên, thông tin học viên sẽ được ghi đè theo thông tin của Mã học viên truyền lên lần cuối cùng.
- Sở Xây dựng chỉ truyền thông tin học viên một lần duy nhất để phục vụ công tác quản lý của Cục đường bộ
Header Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả
Content-Type an Có = application/ json
Authorization Token an Có Mã token
- Được khởi tạo sau quá trình login
type an 2 Có Mục đích bản tin
Định dạng Mã
= I. Tạo lập dữ liệu
CenterID an 12 Có Mã đơn vị nhà cung cấp
Định dạng: Mã

<!-- tc_page: 47 method: tesseract -->

11

Dữ liệu đầu
vào
Tên trường
Kiểu dữ
liệu
Độ dài kí
tự
Bắt buộc
Mô tả
CenterId
an
12
Có
Mã cơ sở đào tạo
StudentId
an
50
Có
Mã học viên
Name
an
50
Có
Họ và tên học viên
Gender
an
2
Có
Giới tính
Định dạng: Mã
0 - Nam
1 - Nữ
2 - Khác
DateOfBirth
an
20
Có
Ngày sinh
Định dạng: yyyy-MM-
dd'T'HH:mm:ss'Z'
CCCDID
an
50
Có
Số định danh cá nhân
ImageData
an
Có
Ảnh
- Định dạng: JPEG,
PNG chuyển sang
Base64
- Kích thước tối thiểu
là 400 x 600 pixel
Thông tin khóa học
CourseId
an
50
Có
Mã khóa học
StartTime
an
20
Có
Ngày khai giảng
- Định dạng: yyyy-
MM-
dd'T'HH:mm:ss'Z'
EndTime
an
20
Có
Ngày bế giảng
- Định dạng: yyyy-
MM-
dd'T'HH:mm:ss'Z'
CourseType
an
5
Có
Hạng đào tạo
1. Hạng B số tự động
2. Hạng B số cơ khí
3. Hạng C1
4. B lên C1
5. B lên C


<!-- tc_page: 48 method: tesseract -->

12

| | | | | | 6. B lên D1<br>7. B lên D2<br>8. B lên BE<br>9. C1 lên C<br>10. C1 lên D1<br>11. C1 lên D2<br>12. C1 lên C1E<br>13. C lên D1<br>14. C lên D2<br>15. C lên D<br>16. C lên CE<br>17. D1 lên D2<br>18. D1 lên D<br>19. D1 lên D1E<br>20. D2 lên D<br>21. D2 lên D2E<br>22. D lên DE |
|---|---|---|---|---|---|
| | ReportID | an | 20 | Có | Mã báo cáo đăng ký khóa đào tạo xe |
| Dữ liệu trả về | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
| | Code | n | 5 | Có | Mã lỗi<br>- Trạng thái hiện tại của hệ thống<br>- Giá trị: các lỗi 400, 500, 401... |
| | Message | an | 255 | Có | Thông tin chi tiết lỗi<br>- Nội dung tương ứng với Mã lỗi |

b) Tiếp nhận thông tin cập nhật học viên

| Thông số | Mô tả |
|---|---|
| URL | https://api/v1/data/student |
| Phương thức | POST |
| Mô tả | API cho phép cập nhật thông tin học viên gửi lên máy chủ Cục Đường bộ Việt Nam phục vụ cho công tác hiển thị thông tin học viên |
| Yêu cầu khác | - Máy chủ cơ sở đào tạo, Sở xây dựng có trách nhiệm lưu trữ dữ liệu thông tin của học viên. |

<!-- tc_page: 49 method: tesseract -->

13

- Yêu cầu Sở xây dựng đảm bảo thông tin Mã học viên - StudentID không trùng. Trường hợp trùng Mã học viên, thông tin học viên sẽ được ghi đè theo thông tin của Mã học viên truyền lên lần cuối cùng.
- Sở Xây dựng chỉ truyền thông tin học viên một lần duy nhất để phục vụ công tác quản lý của Cục đường bộ
Header
Tên trường
Kiểu dữ liệu
Độ dài kí tự
Bắt buộc
Mô tả
Content-Type
an
Có
= application/ json
Authorization Token
an
Có
Mã token
- Được khởi tạo sau quá trình login
type
an
2
Có
Mục đích bản tin Định dạng Mã
= U. Cập nhật dữ liệu
CenterID
an
12
Có
Mã đơn vị nhà cung cấp
Định dạng: Mã
Dữ liệu đầu vào
Tên trường
Kiểu dữ liệu
Độ dài kí tự
Bắt buộc
Mô tả
CenterId
an
12
Có
Mã cơ sở đào tạo
StudentId
an
50
Có
Mã học viên
Name
an
50
Có
Họ và tên học viên
Gender
an
2
Có
Giới tính
Định dạng: Mã
0 - Nam
1 - Nữ
2 - Khác
DateOfBirth
an
20
Có
Ngày sinh
Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
CCCDID
an
50
Có
Số định danh cá nhân
ImageData
an
Có
Ảnh
- Định dạng: JPEG, PNG chuyển sang Base64
- Kích thước tối thiểu là 400 x 600 pixel


<!-- tc_page: 50 method: tesseract -->

Thông tin khóa học
CourseId an 50 Có Mã khóa học
StartTime an 20 Có Ngày khai giảng
- Định dạng: yyyy-
MM-
dd'T'HH:mm:ss'Z'
EndTime an 20 Có Ngày bế giảng
- Định dạng: yyyy-
MM-
dd'T'HH:mm:ss'Z'
CourseType an 5 Có Hạng đào tạo
Thuộc danh mục hạng
đào tạo
- Các giá trị:
1. Hạng B số tự động
2. Hạng B số cơ khí
3. Hạng C1
4. B lên C1
5. B lên C
6. B lên D1
7. B lên D2
8. B lên BE
9. C1 lên C
10. C1 lên D1
11. C1 lên D2
12. C1 lên C1E
13. C lên D1
14. C lên D2
15. C lên D
16. C lên CE
17. D1 lên D2
18. D1 lên D
19. D1 lên D1E
20. D2 lên D
21. D2 lên D2E
22. D lên DE


<!-- tc_page: 51 method: tesseract -->

| | ReportID | an | 20 | Có | Mã báo cáo đăng ký khóa đào tạo xe |
|---|---|---|---|---|---|
| Dữ liệu trả về | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
| | Code | n | 5 | Có | Mã lỗi<br>- Trạng thái hiện tại của hệ thống<br>- Giá trị: các lỗi 400, 500, 401... |
| | Message | an | 255 | Có | Thông tin chi tiết lỗi<br>- Nội dung tương ứng với Mã lỗi |
c) Tiếp nhận thông tin phiên học
| Thông số | Mô tả |
|---|---|
| URL | https://api/v1/training/sessions |
| Phương thức | POST |
| Mô tả | - API cho phép tạo mới thông tin phiên học gửi lên máy chủ Cục Đường bộ Việt Nam<br>- Một phiên học có rất nhiều loại dữ liệu đi kèm theo: bắt đầu phiên học, trong phiên học và kết thúc phiên học. Dữ liệu bao gồm của cả học viên và giáo viên.<br>- Để truyền được các loại dữ liệu này thì cần định nghĩa các loại dữ liệu:<br>+ Dữ liệu đăng nhập: LoginData (Cả giáo viên và học viên).<br>+ Dữ liệu đăng xuất: LogoutData (Chỉ học viên).<br>+ Dữ liệu quảng đường học lái xe: PositionData (thời gian, tọa độ, vận tốc, khoảng cách tích lũy).<br>+ Dữ liệu tọa độ, vận tốc, thời gian, quãng đường trong phiên học ghi nhận với tần suất không quá 30s.<br>+ Dữ liệu xác thực khuôn mặt của học viên theo tần suất mỗi 5 phút<br>- Một bộ dữ liệu gồm các nhóm dữ liệu như trên gọi là dữ liệu 01 phiên học. Tổng hợp thời gian học trong từng phiên học ta có tổng thời gian học. Tổng hợp quãng đường trong từng phiên học ta có tổng quãng đường học |
| Yêu cầu khác | Trước khi truyền dữ liệu phiên học yêu cầu cơ sở đào tạo truyền đầy đủ thông tin cơ sở gồm thông tin của học viên, giáo viên, xe tập lái, khóa học của phiên học tương ứng |
| Header | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
|---|---|---|---|---|---|
| | Content-Type | an | | Có | = application/ json |

<!-- tc_page: 52 method: tesseract -->

16

Authorization Token | an | | Có | Mã token
- Được khởi tạo sau quá trình login
type | an | 2 | Có | Mục đích bản tin
Định dạng Mã =I. Tạo lập dữ liệu
CenterID | an | 12 | Có | Mã đơn vị nhà cung cấp
Định dạng Mã
Dữ liệu đầu vào | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả
CenterID | an | 12 | Có | Mã cơ sở đào tạo
SessionGuid | an | 50 | Có | Mã phiên học
TutorId | an | 50 | Có | Mã giáo viên
StudentId | an | 50 | Có | Mã học viên
VehiclePlate | an | 20 | Có | Biển số xe
ImeiDat | an | 20 | Có | Số imei thiết bị DAT
SerialDat | an | 20 | Có | Số serial thiết bị DAT
StartTime | an | 20 | Có | Thời gian bắt đầu phiên học
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
EndTime | an | 20 | Có | Thời gian kết thúc phiên học
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
ProviderReceiveTime | an | 20 | Có | Thời gian máy chủ NCC, CSĐT nhận được dữ liệu cuối cùng của phiên học từ thiết bị giám sát trên xe tập lái
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'

<!-- tc_page: 53 method: tesseract -->

17

| StudentLoginData | object | | Có | Thông tin đăng nhập của học viên |
| Time | an | 20 | Có | Thời gian thực hiện thao tác<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| Latitude | n | 11,8 | Có | Vĩ độ<br>- Theo chuẩn WGS84 |
| Longitude | n | 11,8 | Có | Kinh độ<br>- Theo chuẩn WGS84 |
| ImageData | | | Có | Ảnh đăng nhập<br>- Định dạng: JPEG, PNG chuyển sang Base64 |
| PositionData | array | | Có | Danh sách các điểm lộ trình trong phiên học (30s ghi nhận 1 lần) |
| Time | an | 20 | Có | Thời gian ghi nhận vị trí<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| Latitude | n | 11,8 | Có | Vĩ độ<br>- Theo chuẩn WGS84 |
| Longitude | n | 11,8 | Có | Kinh độ<br>- Theo chuẩn WGS84 |
| Speed | n | 20,6 | Có | Vận tốc tại thời điểm ghi nhận |
| VerifyResultData | array | | Có | Danh sách kết quả xác thực (5 phút/ lần) |
| ImageData | | | Có | Ảnh xác thực<br>- Định dạng: JPEG, PNG chuyển sang Base64 |
| VerifyResult | n | 1 | Có | Kết quả xác thực<br>Định dạng Mã |

<!-- tc_page: 54 method: tesseract -->

18

| | | | | | Các giá trị:<br>- 1. true<br>- 0. false |
|---|---|---|---|---|---|
| | StudentLogoutData | object | | Có | Thông tin đăng xuất của học viên |
| | Time | an | 20 | Có | Thời gian thực hiện thao tác<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| | Latitude | n | 11,8 | Có | Vĩ độ<br>- Theo chuẩn WGS84 |
| | Longitude | n | 11,8 | Có | Kinh độ<br>- Theo chuẩn WGS84 |
| | ImageData | | | Có | Ảnh đăng xuất<br>- Định dạng: JPEG, PNG chuyển sang Base64 |
| | TotalDistance | n | 20,6 | Có | Tổng quãng đường di chuyển<br>- Đơn vị mét (m) |
| | TotalTime | n | 20,6 | Có | Tổng thời gian đào tạo trên xe<br>- Đơn vị giây (s) |
| Dữ liệu trả về | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
| | Code | n | 5 | Có | Mã lỗi<br>- Trạng thái hiện tại của hệ thống<br>- Giá trị: các lỗi 400, 500, 401... |
| | Message | an | 255 | Có | Thông tin chi tiết lỗi<br>- Nội dung tương ứng với Mã lỗi |

đ) Tiếp nhận thông tin cập nhật phiên học


<!-- tc_page: 55 method: tesseract -->

19

Thông số Mô tả
URL https://api/v1/training/sessions
POST - API cho phép cập nhật thông tin phiên học gửi lên máy chủ Cục Đường bộ Việt
Nam - Một phiên học có rất nhiều loại dữ liệu đi kèm theo: bắt đầu phiên học, trong phiên học và kết thúc phiên học. Dữ liệu bao gồm của cả học viên và giáo viên.
- Để truyền được các loại dữ liệu này thì cần định nghĩa các loại dữ liệu:
+ Dữ liệu đăng nhập: LoginData (Cả giáo viên và học viên).
+ Dữ liệu đăng xuất: LogoutData (Chỉ học viên).
+ Dữ liệu quảng đường học lái xe: PositionData (thời gian, tọa độ, vận tốc, khoảng cách tích lũy).
+ Dữ liệu tọa độ, vận tốc, thời gian, quãng đường trong phiên học ghi nhận với tần suất không quá 30s.
+ Dữ liệu xác thực khuôn mặt của học viên theo tuần suất mỗi 5 phút
- Một bộ dữ liệu gồm các nhóm dữ liệu như trên gọi là dữ liệu 01 phiên học. Tổng hợp thời gian học trong từng phiên học ta có Tổng thời gian học. Tổng hợp quãng đường trong từng phiên học ta có Tổng quãng đường học
Yêu cầu Trước khi truyền dữ liệu phiên học yêu cầu cơ sở đào tạo truyền đầy đủ thông tin
khác cơ sở gồm thông tin của học viên, giáo viên, xe tập lái, khóa học của phiên học
tương ứng
Header Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả
Content-Type an Có = application/ json
Authorization an Có Mã token
Token - Được khởi tạo sau quá trình login
type an 2 Có Mục đích bản tin
Định dạng Mã
=U. Cập nhật dữ liệu
CenterID an 12 Có Mã đơn vị nhà cung cấp
Định dạng Mã
Dữ liệu đầu Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả
vào
CenterID an 12 Có Mã cơ sở đào tạo
SessionGuid an 50 Có Mã phiên học


<!-- tc_page: 56 method: tesseract -->

20

| TutorId | an | 50 | Có | Mã giáo viên |
| StudentId | an | 50 | Có | Mã học viên |
| VehiclePlate | an | 20 | Có | Biển số xe |
| ImeiDat | an | 20 | Có | Số imei thiết bị DAT |
| SerialDat | an | 20 | Có | Số serial thiết bị DAT |
| StartTime | an | 20 | Có | Thời gian bắt đầu phiên học<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| EndTime | an | 20 | Có | Thời gian kết thúc phiên học<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| ProviderReceiveTime | an | 20 | Có | Thời gian máy chủ NCC, CSĐT nhận được dữ liệu cuối cùng của phiên học từ thiết bị giám sát trên xe tập lái<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| StudentLoginData | object | | Có | Thông tin đăng nhập của học viên |
| Time | an | 20 | Có | Thời gian thực hiện thao tác<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| Latitude | n | 11,8 | Có | Vĩ độ<br>- Theo chuẩn WGS84 |
| Longitude | n | 11,8 | Có | Kinh độ<br>- Theo chuẩn WGS84 |
| ImageData | | | Có | Ảnh đăng nhập |


<!-- tc_page: 57 method: tesseract -->

21

| | | | | - Định dạng: JPEG, PNG chuyển sang Base64 |
| PositionData | array | | Có | Danh sách các điểm lộ trình trong phiên học (30s ghi nhận 1 lần) |
| Time | an | 20 | Có | Thời gian ghi nhận vị trí<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| Latitude | n | 11,8 | Có | Vĩ độ<br>- Theo chuẩn WGS84 |
| Longitude | n | 11,8 | Có | Kinh độ<br>- Theo chuẩn WGS84 |
| Speed | n | 20,6 | Có | Vận tốc tại thời điểm ghi nhận |
| VerifyResultData | array | | Có | Danh sách kết quả xác thực (5 phút/ lần) |
| ImageData | | | Có | Ảnh xác thực<br>- Định dạng: JPEG, PNG chuyển sang Base64 |
| VerifyResult | n | 1 | Có | Kết quả xác thực<br>Định dạng Mã<br>Các giá trị:<br>- 1. true<br>- 0. false |
| StudentLogoutData | object | | Có | Thông tin đăng xuất của học viên |
| Time | an | 20 | Có | Thời gian thực hiện thao tác<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| Latitude | n | 11,8 | Có | Vĩ độ<br>- Theo chuẩn WGS84 |


<!-- tc_page: 58 method: tesseract -->

22
Longitude n 11,8 Có Kinh độ
- Theo chuẩn WGS84
ImageData Có Ảnh đăng xuất
- Định dạng: JPEG,
PNG chuyển sang
Base64
TotalDistance n 20,6 Có Tổng quãng đường di
chuyển
- Đơn vị mét (m)
TotalTime n 20,6 Có Tổng thời gian đào tạo trên xe
- Đơn vị giây (s)
Dữ liệu trả về
Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả
Code n 5 Có Mã lỗi
- Trạng thái hiện tại của hệ thống
- Giá trị: các lỗi 400, 500, 401...
Message an 255 Có Thông tin chi tiết lỗi
- Nội dung tương ứng
với Mã lỗi
6. Các hàm đối soát chi tiết
a) Đối soát dữ liệu tiếp nhận học viên
Thông số Mô tả
URL https://api/v1/data/getStudent
Phương thức POST
Mô tả API này cho phép tiếp nhận và phản hồi thông tin đối soát dữ liệu tiếp nhận học viên từ Sở Xây dựng gửi lên máy chủ Cục đường bộ Việt Nam và phản hồi
Header
Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả
Content-Type an Có = application/ json
Authorization Token an Có - Được khởi tạo sau quá trình login
type an 2 Có Định dạng: Mã


<!-- tc_page: 59 method: tesseract -->

23

- GTMĐ
= V. Đối soát dữ
liệu
CenterID an 12 Có Mã đơn vị nhà
cung cấp
Định dạng: Mã
Dữ liệu đầu
Tên trường
Kiểu dữ
Độ dài kí
Bắt buộc
Mô tả
vào
liệu
tự
CenterId an 12 Có Mã cơ sở đào tạo
StudentId an 50 Có Mã học viên
CourseId an 50 Có Mã khóa học
Dữ liệu trả về
Kiểu dữ Độ dài kí
Tên trường
Mô tả
liệu
tự
CenterId an 12 Mã cơ sở đào tạo
StudentId an 50 Mã học viên
Name an 50 Họ và tên học viên
Gender an 2 Giới tính
Định dạng: Mã
0 - Nam
1 - Nữ
2 - Khác
DateOfBirth an 20 Ngày sinh
Định dạng yyyy-MM-
dd'T'HH:mm:ss'Z'
an 50 Số định danh cá nhân
CCCDID
Thông tin khóa học
CourseId an 50 Mã khóa học
StartTime an 20 Ngày khai giảng
- Định dạng: yyyy-MM-
dd'T'HH:mm:ss'Z'
EndTime an 20 Ngày bế giảng
- Định dạng: yyyy-MM-
dd'T'HH:mm:ss'Z'
CourseType an 5 Hạng đào tạo
Định dạng Mã
Thuộc danh mục hạng đào tạo


<!-- tc_page: 60 method: tesseract -->

- Các giá trị:
1. Hạng B số tự động
2. Hạng B số cơ khí
3. Hạng C1
4. B lên C1
5. B lên C
6. B lên D1
7. B lên D2
8. B lên BE
9. C1 lên C
10. C1 lên D1
11. C1 lên D2
12. C1 lên C1E
13. C lên D1
14. C lên D2
15. C lên D
16. C lên CE
17. D1 lên D2
18. D1 lên D
19. D1 lên D1E
20. D2 lên D
21. D2 lên D2E
22. D lên DE
ReportID an 20 Mã báo cáo đăng ký khóa đào
tạo Xe
b) Đối soát dữ liệu tiếp nhận phiên học
Thông số Mô tả
URL https://api/v1/data/getSessions
Phương thức POST
API này cho phép tiếp nhận và phản hồi thông tin đối soát dữ liệu tiếp nhận
phiên học từ Cơ sở đào tạo gửi lên máy chủ Cục đường bộ Việt Nam và phản
hồi
Header Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả
Content-Type an Có = application/ json
Authorization Token an Có - Được khởi tạo sau quá trình login


<!-- tc_page: 61 method: tesseract -->

25

Dữ liệu đầu vào | type | an | 2 | Có | Định dạng: Mã
- GTMĐ = V. Đối soát dữ liệu
CenterID | an | 12 | Có | Mã đơn vị nhà cung cấp
Định dạng: Mã
Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả
| array | | | Thông tin phiên học
StudentId | an | 50 | Có | Mã học viên
SessionGuid | an | 50 | Có | Mã phiên học
Dữ liệu trả về | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Mô tả
CenterID | an | 12 | Mã cơ sở đào tạo
SessionGuid | an | 50 | Mã phiên học
TutorId | an | 50 | Mã giáo viên
StudentId | an | 50 | Mã học viên
VehiclePlate | an | 20 | Biển số xe
ImeiDat | an | 20 | Số imei thiết bị DAT
SerialDat | an | 20 | Số serial thiết bị DAT
StartTime | an | 20 | Thời gian bắt đầu phiên học
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
EndTime | an | 20 | Thời gian kết thúc phiên học
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
ProviderReceiveTime | an | 20 | Thời gian máy chủ NCC, CSĐT nhận được dữ liệu cuối cùng của phiên học từ thiết bị giám sát trên xe tập lái
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
StudentLoginData | object | | Thông tin đăng nhập của học viên
Time | an | 20 | Thời gian thực hiện thao tác

<!-- tc_page: 62 method: tesseract -->

- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
Latitude
n
11,8
Vĩ độ
- Theo chuẩn WGS84
Longitude
n
11,8
Kinh độ
- Theo chuẩn WGS84
PositionData
array
Danh sách các điểm lộ trình trong phiên học (30s ghi nhận 1 lần)
Time
an
20
Thời gian ghi nhận vị trí
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
Latitude
n
11,8
Vĩ độ
- Theo chuẩn WGS84
Longitude
n
11,8
Kinh độ
- Theo chuẩn WGS84
Speed
n
20,6
Vận tốc tại thời điểm ghi nhận
StudentLogoutData
object
Thông tin đăng xuất của học viên
Time
an
20
Thời gian thực hiện thao tác
- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z'
Latitude
n
11,8
Vĩ độ
- Theo chuẩn WGS84
Longitude
n
11,8
Kinh độ
- Theo chuẩn WGS84
TotalDistance
n
20,6
Tổng quãng đường di chuyển
- Đơn vị mét (m)
TotalTime
n
20,6
Tổng thời gian đào tạo trên xe
- Đơn vị giây (s)
7. Các hàm đối soát danh sách
a) Đối soát danh sách dữ liệu tiếp nhận học viên
Thông số
Mô tả
URL
https://api/v1/data/getListStudent
Phương thức
POST

<!-- tc_page: 63 method: tesseract -->

27

Mô tả | API này cho phép tiếp nhận và phản hồi thông tin đối soát dữ liệu tiếp nhận học viên từ Sở Xây dựng gửi lên máy chủ Cục đường bộ Việt Nam và phản hồi

Header
Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả
Content-Type | an | | Có | = application/ json
Authorization Token | an | | Có | - Được khởi tạo sau quá trình login
type | an | 2 | Có | Định dạng: Mã
- GTMĐ
= V. Đối soát dữ liệu
CenterID | an | 12 | Có | Mã đơn vị nhà cung cấp
Định dạng: Mã

Dữ liệu đầu vào
Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả
VerifyType | an | 2 | Có | Loại đối soát
Định dạng Mã
Các giá trị:
I. Tạo lập dữ liệu
U. Cập nhật dữ liệu
D. Xóa dữ liệu
Verify | array | | Có |
CenterId | an | 12 | Có | Mã cơ sở đào tạo
StudentId | an | 50 | Có | Mã học viên
CourseId | an | 50 | Có | Mã khóa học

Dữ liệu trả về
Tên trường | Kiểu dữ liệu | Độ dài kí tự | Mô tả
VerifyType | an | 2 | Loại đối soát
Định dạng Mã
Các giá trị:
I. Tạo lập dữ liệu
U. Cập nhật dữ liệu
Time | an | 20 | Thời gian nhận dữ liệu


<!-- tc_page: 64 method: tesseract -->

28

| | | | Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| :--- | :--- | :--- | :--- |
| CenterId | an | 12 | Mã cơ sở đào tạo |
| StudentId | an | 50 | Mã học viên |
| Name | an | 50 | Họ và tên học viên |
| Gender | an | 2 | Giới tính<br>Định dạng: Mã<br>0 - Nam<br>1 - Nữ<br>2 - Khác |
| DateOfBirth | an | 20 | Ngày sinh<br>Định dạng yyyy-MM-dd'T'HH:mm:ss'Z' |
| CCCDID | an | 50 | Số định danh cá nhân |
| | | | Thông tin khóa học |
| CourseId | an | 50 | Mã khóa học |
| StartTime | an | 20 | Ngày khai giảng<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| EndTime | an | 20 | Ngày bế giảng<br>- Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| CourseType | an | 5 | Hạng đào tạo<br>Định dạng Mã<br>Thuộc danh mục hạng đào tạo<br>- Các giá trị:<br>1. Hạng B số tự động<br>2. Hạng B số cơ khí<br>3. Hạng C1<br>4. B lên C1<br>5. B lên C<br>6. B lên D1<br>7. B lên D2<br>8. B lên BE<br>9. C1 lên C<br>10. C1 lên D1 |


<!-- tc_page: 65 method: tesseract -->

11. C1 lên D2
12. C1 lên C1E
13. C lên D1
14. C lên D2
15. C lên D
16. C lên CE
17. D1 lên D2
18. D1 lên D
19. D1 lên D1E
20. D2 lên D
21. D2 lên D2E
22. D lên DE
ReportID an 20 Mã báo cáo đăng ký khóa đào tạo xe
b) Đối soát danh sách dữ liệu tiếp nhận phiên học
Thông số Mô tả
URL https://api/v1/data/getListSessions
Phương thức POST
Mô tả API này cho phép tiếp nhận và phản hồi thông tin đối soát dữ liệu tiếp nhận phiên học từ Cơ sở đào tạo gửi lên máy chủ Cục đường bộ Việt Nam và phản hồi
Header Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả
Content-Type an Có = application/ json
Authorization Token an Có - Được khởi tạo sau quá trình login
type an 2 Có Định dạng: Mã
- GTMĐ
= V. Đối soát dữ liệu
CenterID an 12 Có Mã đơn vị nhà cung cấp
Định dạng: Mã
<!-- source_pdf_pages: 65-66; bounded input-grid normalization; original values retained -->
<!-- tc_page: 66 method: tesseract -->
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


