"""Explicit source-relative validation authoring; no TRAIN/test text or provider use."""
from pathlib import Path
from collections import Counter
import re
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, sha_bytes, write_stage
from tools.data.train432_normalize_metadata import digest

SLOTS = ROOT/'reports/train432-pretrain-v3/04-frozen-evaluation-final/evaluation-slots.jsonl'
OUT = ROOT/'reports/train432-pretrain-v3/05-validation-authoring'
TOKENIZER = Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')

# One primary entry per frozen validation slot, in its stable allocation order.
# Query and answer authored after reading every primary body and its witnesses.
AUTHORED = {
1: ('Xe bốn bánh có gắn động cơ kinh doanh chở hàng phải dán phù hiệu gì, theo mẫu nào và ở đâu?', 'Phải có phù hiệu “XE CHỞ HÀNG” theo Mẫu số 11 Phụ lục XIII, dán cố định phía bên phải mặt trong kính trước của xe.'),
2: ('Cơ sở đăng kiểm thuộc trường hợp vi phạm tại khoản 1 Điều 15 bị tạm đình chỉ kiểm định bao lâu?', 'Thời hạn tạm đình chỉ hoạt động kiểm định là 01 tháng.'),
3: ('Người đi bộ mang đồ cồng kềnh làm cản trở giao thông thì bị phạt bao nhiêu?', 'Người đi bộ mang, vác vật cồng kềnh gây cản trở giao thông bị phạt từ 400.000 đồng đến 600.000 đồng.'),
4: ('Tôi có IDP do Việt Nam cấp theo Công ước năm 1968, dùng ngay tại Việt Nam được không?', 'Không. IDP do Việt Nam cấp theo Công ước về giao thông đường bộ năm 1968 không có giá trị sử dụng trong lãnh thổ Việt Nam.'),
5: ('Thông tư 155/2025/TT-BTC điều chỉnh những nội dung nào về lệ phí đăng ký, cấp biển phương tiện giao thông?', 'Thông tư quy định mức thu, chế độ thu, nộp, miễn lệ phí đăng ký, cấp biển phương tiện giao thông, tức lệ phí cấp chứng nhận đăng ký xe và biển số xe cơ giới.'),
6: ('CSGT có thể dùng những tín hiệu nào từ gậy, còi, loa và phương tiện tuần tra để ra hiệu dừng xe?', 'Có thể dùng một hoặc kết hợp đồng thời các tín hiệu: gậy chỉ huy giao thông, còi, loa, tín hiệu ưu tiên của phương tiện tuần tra, kiểm soát.'),
7: ('Muốn dùng xe bốn bánh có gắn động cơ kinh doanh chở hàng, giấy phép kinh doanh vận tải của đơn vị phải có nội dung gì? Xe phải dán phù hiệu nào?', 'Giấy phép kinh doanh vận tải phải có loại hình kinh doanh vận tải bằng xe bốn bánh có gắn động cơ. Xe phải có phù hiệu “XE CHỞ HÀNG” theo Mẫu số 11 Phụ lục XIII, dán cố định phía bên phải mặt trong kính trước.'),
8: ('Cơ sở đăng kiểm tự ý tẩy xóa phiếu kết quả kiểm định có thuộc diện bị tạm đình chỉ không?', 'Có. Tự ý sửa chữa, tẩy xóa, xóa bỏ phiếu lập hồ sơ phương tiện hoặc phiếu kết quả kiểm định phương tiện là trường hợp bị tạm đình chỉ hoạt động.'),
9: ('Người đi bộ vào đường cao tốc bị phạt mức nào, và quy định này loại trừ ai?', 'Phạt từ 400.000 đồng đến 600.000 đồng; loại trừ người phục vụ việc quản lý, bảo trì đường cao tốc.'),
10: ('Sân sát hạch mô tô dùng máy tính thi lý thuyết và chấm điểm tự động trong hình phải đáp ứng những hạng mục kỹ thuật nào?', 'Theo Quy chuẩn kỹ thuật quốc gia về trung tâm sát hạch lái xe cơ giới đường bộ, gồm hình các bài sát hạch; xe sát hạch; thiết bị sát hạch lý thuyết và thực hành lái xe trong hình; phòng chờ, phòng sát hạch lý thuyết, phòng điều hành thiết bị chấm điểm thực hành trong hình.'),
11: ('Ngoài người nộp lệ phí, những ai thuộc đối tượng áp dụng của Thông tư 155/2025/TT-BTC?', 'Tổ chức thu lệ phí và các tổ chức, cá nhân khác có liên quan đến thu, nộp, miễn lệ phí cấp chứng nhận đăng ký xe và biển số xe cơ giới.'),
12: ('Khi kiểm soát tại một điểm trên đường hoặc Trạm CSGT, cán bộ ra hiệu dừng xe bằng gậy và còi thế nào? Người lái nhận hiệu lệnh phải làm gì?', 'Cán bộ chọn vị trí phù hợp, đứng nghiêm hướng về xe, phát hiệu lệnh ở khoảng cách an toàn; tay phải đưa gậy lên, chỉ vào xe, đồng thời thổi hồi còi dứt khoát và hướng dẫn xe dừng an toàn. Người lái phải giảm tốc độ, dừng vào vị trí theo hướng dẫn.'),
13: ('Cho người không được cơ sở đăng kiểm phân công sử dụng tài khoản đăng cảnh báo xe trên phần mềm kiểm định có dẫn đến tạm đình chỉ không?', 'Có. Cung cấp tài khoản đăng nhập để đăng tải thông tin cảnh báo xe cơ giới, xe máy chuyên dùng cho người không được cơ sở phân công quản lý, sử dụng là trường hợp bị tạm đình chỉ hoạt động.'),
14: ('Người đi bộ không nghe hiệu lệnh của người điều khiển giao thông bị phạt từ bao nhiêu đến bao nhiêu?', 'Phạt từ 150.000 đồng đến 250.000 đồng đối với người đi bộ không chấp hành hiệu lệnh, hướng dẫn của người điều khiển hoặc người kiểm soát giao thông.'),
15: ('Nếu sát hạch mô tô bằng bài lý thuyết trên giấy và chấm điểm trực tiếp trong hình thì sân tập phải có những hạng mục gì?', 'Phải đáp ứng Quy chuẩn kỹ thuật quốc gia về trung tâm sát hạch lái xe cơ giới đường bộ, gồm hình các bài sát hạch, xe sát hạch, phòng chờ sát hạch và phòng sát hạch lý thuyết.'),
16: ('Đăng ký, cấp biển cho xe máy chuyên dùng và xe quân đội dùng vào quốc phòng có nằm trong Thông tư 155/2025/TT-BTC không?', 'Không. Thông tư không áp dụng với việc cấp chứng nhận đăng ký, biển số cho xe máy chuyên dùng tham gia giao thông đường bộ và xe cơ giới của quân đội sử dụng vào mục đích quốc phòng.'),
17: ('Xe tuần tra ở cùng chiều phía sau xe cần kiểm soát thì CSGT ra hiệu dừng bằng cách nào, và khi nào được vượt lên?', 'CSGT dùng loa, phát tín hiệu ưu tiên và hướng dẫn dừng ở vị trí phù hợp, an toàn. Khi cần thiết và bảo đảm an toàn, xe tuần tra có thể vượt lên trước, thực hiện hiệu lệnh theo điểm a khoản 3 Điều 13. Người lái nhận tín hiệu phải giảm tốc độ, dừng theo hướng dẫn.'),
18: ('Cơ sở đăng kiểm khác đề nghị cung cấp thông tin hồ sơ phương tiện phục vụ kiểm định nhưng cơ sở đang lưu hồ sơ không cung cấp thì sao?', 'Không cung cấp thông tin lưu trữ hồ sơ phương tiện cho cơ sở đăng kiểm khác trong hoạt động kiểm định khi có đề nghị là trường hợp bị tạm đình chỉ hoạt động.'),
19: ('Người đi bộ đu bám xe đang chạy bị phạt bao nhiêu tiền?', 'Người đi bộ đu, bám vào phương tiện giao thông đang chạy bị phạt từ 400.000 đồng đến 600.000 đồng.'),
20: ('Tại điểm kiểm soát trên đường, tôi nhận được tín hiệu dừng xe của CSGT thì phải xử lý thế nào?', 'Phải giảm tốc độ và dừng phương tiện vào vị trí theo hướng dẫn của Cảnh sát giao thông.'),
21: ('Cơ sở đăng kiểm đã cấp sai giấy chứng nhận, tem kiểm định nhưng không thông báo thu hồi có bị tạm đình chỉ hoạt động không?', 'Có. Không thực hiện việc thông báo thu hồi giấy chứng nhận kiểm định, tem kiểm định đã cấp sai là trường hợp bị tạm đình chỉ hoạt động.'),
22: ('Người đi bộ vượt qua dải phân cách bị phạt mức nào?', 'Người đi bộ vượt qua dải phân cách bị phạt từ 150.000 đồng đến 250.000 đồng.'),
23: ('Ngoài các tín hiệu từ gậy, còi, loa, CSGT còn có thể ra hiệu dừng phương tiện qua những loại tín hiệu nào được liệt kê?', 'Các tín hiệu khác theo quy định của pháp luật được liệt kê gồm biển báo hiệu, cọc tiêu, hàng rào chắn.'),
24: ('Người đi bộ không chấp hành đèn, biển báo hoặc vạch kẻ đường thì mức phạt là bao nhiêu, trừ trường hợp vào cao tốc tại điểm a khoản 2 Điều 10?', 'Phạt từ 150.000 đồng đến 250.000 đồng; quy định loại trừ hành vi tại điểm a khoản 2 Điều 10.'),
25: ('Xe tuần tra đi cùng chiều ở trước xe cần kiểm soát thì cán bộ đưa gậy ra hiệu dừng như thế nào?', 'Cán bộ đưa gậy sang ngang bên phải hoặc trái xe tuần tra tùy phần đường, làn đường xe cần kiểm soát; sau đó đưa gậy thẳng đứng, vuông góc mặt đất, đồng thời dùng còi, loa, tín hiệu ưu tiên và hướng dẫn dừng ở vị trí phù hợp, an toàn.'),
26: ('Lái xe vệ sinh môi trường không chạy đúng tuyến, phạm vi, thời gian quy định trong đô thị thì bị phạt tiền và trừ điểm bằng lái thế nào?', 'Phạt từ 2.000.000 đồng đến 3.000.000 đồng và trừ 02 điểm giấy phép lái xe.'),
27: ('Địa điểm giải quyết vi phạm giao thông phải có điều kiện chỗ ngồi và niêm yết những thông tin gì?', 'Phải ở vị trí thuận lợi, diện tích phù hợp, trang nghiêm, có chỗ ngồi; niêm yết sơ đồ nơi làm việc, lịch tiếp công dân, biển chức danh cán bộ, số điện thoại, nội quy, hòm thư góp ý và nội dung một số văn bản liên quan đến tuần tra, kiểm soát, xử lý vi phạm.'),
28: ('Lái xe ô tô chở phế thải chạy không đúng tuyến, phạm vi, thời gian quy định trong đô thị bị phạt tiền và trừ điểm thế nào?', 'Phạt từ 2.000.000 đồng đến 3.000.000 đồng và trừ 02 điểm giấy phép lái xe.'),
29: ('Tôi nộp phạt qua Cổng dịch vụ công: ai gửi thông tin xử phạt lên và Cổng thông báo cho tôi qua đâu?', 'Người có thẩm quyền xử phạt gửi thông tin lên Cổng dịch vụ công. Cổng tự động thông báo qua số điện thoại người vi phạm đã cung cấp cho cơ quan Công an khi lập biên bản hoặc đăng ký xe.'),
30: ('Người lái ô tô cứu thương không lắp thiết bị giám sát hành trình bị phạt tiền và trừ điểm bằng lái ra sao?', 'Phạt từ 3.000.000 đồng đến 5.000.000 đồng và trừ 02 điểm giấy phép lái xe.'),
31: ('Khi người vi phạm đến giải quyết, quyết định xử phạt được giao cho những ai?', 'Giao cho người bị xử phạt hoặc người đại diện hợp pháp, người được ủy quyền của người bị xử phạt.'),
32: ('Nếu lái ô tô cứu thương làm sai lệch dữ liệu thiết bị giám sát hành trình thì bị phạt tiền và trừ bao nhiêu điểm giấy phép lái xe?', 'Phạt từ 3.000.000 đồng đến 5.000.000 đồng và trừ 02 điểm giấy phép lái xe.'),
33: ('Khi người vi phạm đến giải quyết, phải thông báo những nội dung xử phạt và kết quả ghi nhận vi phạm nào?', 'Thông báo hình thức, mức xử phạt, biện pháp ngăn chặn, biện pháp trừ điểm giấy phép lái xe theo mẫu số 02, biện pháp khác và kết quả thu thập hành vi vi phạm bằng phương tiện, thiết bị kỹ thuật nghiệp vụ theo quy định.'),
34: ('Lái ô tô cứu thương có lắp thiết bị ghi nhận hình ảnh người lái nhưng thiết bị không có tác dụng khi xe tham gia giao thông thì bị phạt bao nhiêu?', 'Phạt từ 1.000.000 đồng đến 2.000.000 đồng.'),
35: ('Người vi phạm mang biên lai nộp phạt đến thì cán bộ phải xử lý chứng từ đó thế nào?', 'Tiếp nhận, kiểm tra, đối chiếu biên lai hoặc chứng từ thu, nộp tiền phạt khác theo quy định với hồ sơ vi phạm hành chính và lưu hồ sơ.'),
36: ('Hành khách gây mất trật tự trên xe bị phạt mức nào?', 'Phạt từ 100.000 đồng đến 200.000 đồng.'),
37: ('Khi giải quyết trực tiếp, tang vật, phương tiện và giấy tờ bị tạm giữ hoặc tước quyền sử dụng theo thủ tục hành chính được trả lại cho ai?', 'Trả lại cho người bị xử phạt.'),
38: ('Hành khách đe dọa hoặc xâm phạm sức khỏe lái xe hay nhân viên phục vụ trên xe bị phạt bao nhiêu?', 'Phạt từ 2.000.000 đồng đến 3.000.000 đồng.'),
39: ('Tôi làm mất biên bản vi phạm rồi mới đến giải quyết thì cán bộ phải đối chiếu gì?', 'Phải đối chiếu kỹ thông tin về nhân thân của người vi phạm với hồ sơ vi phạm.'),
40: ('Hành khách mang hóa chất độc hại lên xe chở khách bị phạt tiền thế nào và có bị tịch thu số hóa chất đó không?', 'Phạt từ 1.000.000 đồng đến 2.000.000 đồng và bị tịch thu hóa chất độc hại mang theo trên xe chở khách.'),
41: ('Đến giải quyết theo thông báo vi phạm giao thông, người vi phạm được xem bằng chứng ghi bằng thiết bị kỹ thuật như thế nào?', 'Cán bộ kiểm tra, đối chiếu thông tin trên giấy thông báo và giấy tờ tùy thân; cho người vi phạm xem kết quả thu thập hành vi vi phạm bằng phương tiện, thiết bị kỹ thuật nghiệp vụ; lập biên bản và xử lý theo quy định.'),
42: ('Hành khách mang chất dễ cháy, nổ lên xe chở khách bị phạt tiền và áp dụng hình thức bổ sung nào?', 'Phạt từ 1.000.000 đồng đến 2.000.000 đồng và bị tịch thu chất dễ cháy, nổ mang theo trên xe chở khách.'),
43: ('Tôi đã nộp phạt qua Cổng dịch vụ công, người có thẩm quyền dùng biên lai điện tử để làm gì?', 'Tra cứu biên lai điện tử do Cổng dịch vụ công gửi về để in, lưu hồ sơ và làm căn cứ trả lại giấy tờ bị tạm giữ, gỡ bỏ thông tin tạm giữ trên ứng dụng, cơ sở dữ liệu, phần mềm theo quy định tại điểm d khoản 2 Điều 23.'),
44: ('Hành khách tự ý mở cửa khi xe đang chạy bị phạt bao nhiêu tiền?', 'Phạt từ 1.000.000 đồng đến 2.000.000 đồng.'),
45: ('Nộp phạt qua Cổng dịch vụ công thì giấy tờ bị tước được trả bằng cách nào và vào lúc nào?', 'Người có thẩm quyền trả giấy tờ qua dịch vụ bưu chính công ích; giấy tờ bị tước được trả khi hết thời hạn tước quyền sử dụng.'),
46: ('Hành khách không chấp hành hướng dẫn của nhân viên phục vụ trên xe về bảo đảm trật tự, an toàn giao thông bị phạt thế nào?', 'Phạt từ 100.000 đồng đến 200.000 đồng.'),
47: ('Muốn tra cứu quyết định và nộp phạt trên Cổng dịch vụ công thì tôi dùng số nào, và có đăng ký nhận lại giấy tờ qua bưu chính được không?', 'Truy cập bằng số quyết định xử phạt đã được thông báo hoặc số biên bản vi phạm hành chính để tra cứu, nộp phạt và đăng ký nhận lại giấy tờ bị tạm giữ, tước qua dịch vụ bưu chính công ích.'),
48: ('Người lái xe mô tô chở hàng vượt khối lượng cho phép của xe bị phạt bao nhiêu?', 'Phạt từ 400.000 đồng đến 600.000 đồng.'),
49: ('Trong các đợt cao điểm do ai chỉ đạo thì có thể huy động lực lượng khác trong Công an nhân dân phối hợp CSGT tuần tra, kiểm soát?', 'Các đợt cao điểm bảo đảm trật tự, an toàn giao thông theo chỉ đạo của Bộ Công an, Cục Cảnh sát giao thông hoặc Giám đốc Công an cấp tỉnh.'),
50: ('Người lái xe gắn máy chở hàng che khuất biển số xe bị phạt mức nào?', 'Phạt từ 300.000 đồng đến 400.000 đồng đối với hành vi vận chuyển hàng hóa che khuất biển số, áp dụng cho loại xe có biển số.'),
51: ('Tình hình tai nạn, vi phạm và ùn tắc diễn biến phức tạp có phải trường hợp được huy động lực lượng Công an khác phối hợp CSGT không?', 'Có. Khi tình hình vi phạm trật tự, an toàn giao thông, tai nạn và ùn tắc giao thông diễn biến phức tạp là một trường hợp được huy động.'),
52: ('Người điều khiển xe thô sơ chở hành lý vượt khổ giới hạn cho phép của xe bị phạt mức nào?', 'Phạt từ 400.000 đồng đến 600.000 đồng.'),
53: ('Dịp địa phương tổ chức hoạt động văn hóa, thể thao lớn có thuộc trường hợp huy động lực lượng Công an khác phối hợp CSGT không?', 'Có. Trong thời gian các ngày lễ kỷ niệm, sự kiện chính trị - xã hội, hoạt động văn hóa, thể thao lớn của Nhà nước và địa phương là trường hợp được huy động.'),
54: ('Người lái xe mô tô chằng buộc hàng không an toàn, gây nguy hiểm cho người đi đường thì bị phạt bao nhiêu?', 'Phạt từ 300.000 đồng đến 400.000 đồng.'),
55: ('Ngoài các trường hợp cụ thể, khi trật tự, an toàn giao thông đường bộ ảnh hưởng xấu đến an ninh, trật tự xã hội thì có thể huy động lực lượng Công an khác phối hợp CSGT không?', 'Có. Trường hợp khác mà tình hình trật tự, an toàn giao thông đường bộ gây ảnh hưởng xấu đến an ninh, trật tự, an toàn xã hội là trường hợp được huy động.'),
56: ('Người lái xe thô sơ chở vật liệu xây dựng để rơi vãi xuống đường bị phạt tiền thế nào?', 'Phạt từ 400.000 đồng đến 600.000 đồng.'),
57: ('Ai chịu trách nhiệm chỉ đạo, hướng dẫn, kiểm tra và đôn đốc Công an các đơn vị, địa phương thi hành Thông tư 73/2024/TT-BCA?', 'Cục trưởng Cục Cảnh sát giao thông.'),
58: ('Ban ngày, người lái xe mô tô chở hàng vượt phía trước, phía sau mà thiếu báo hiệu màu đỏ ở hai đầu hàng bị phạt bao nhiêu?', 'Phạt từ 400.000 đồng đến 600.000 đồng khi không có báo hiệu màu đỏ tại điểm đầu và điểm cuối cùng của hàng hóa.'),
59: ('Những thủ trưởng nào ở cơ quan Bộ Công an và cấp tỉnh chịu trách nhiệm thi hành Thông tư 73/2024/TT-BCA?', 'Thủ trưởng các đơn vị trực thuộc cơ quan Bộ Công an và Giám đốc Công an cấp tỉnh.'),
60: ('Người lái xe mô tô đăng ký hoạt động trong Khu kinh tế cửa khẩu quốc tế không có tờ khai tạm nhập, tái xuất bị phạt bao nhiêu?', 'Phạt từ 500.000 đồng đến 1.000.000 đồng.'),
61: ('Công an địa phương gặp vướng mắc khi triển khai Thông tư 73/2024/TT-BCA thì báo cáo về đâu, qua đơn vị nào?', 'Báo cáo về Bộ Công an qua Cục Cảnh sát giao thông để có hướng dẫn kịp thời.'),
62: ('Lái ô tô đăng ký hoạt động trong Khu kinh tế thương mại đặc biệt mà dùng phù hiệu kiểm soát hết giá trị sử dụng bị phạt mức nào?', 'Phạt từ 3.000.000 đồng đến 5.000.000 đồng.'),
63: ('Đơn vị CSGT được khai thác dữ liệu thiết bị giám sát hành trình và hình ảnh người lái xe để làm gì?', 'Để kiểm soát, phát hiện và xử lý các hành vi vi phạm pháp luật về trật tự, an toàn giao thông đường bộ và hành vi vi phạm pháp luật khác theo quy định.'),
64: ('Người lái ô tô đăng ký hoạt động trong Khu kinh tế cửa khẩu quốc tế không có tờ khai phương tiện tạm nhập, tái xuất bị phạt mức nào?', 'Phạt từ 3.000.000 đồng đến 5.000.000 đồng.'),
65: ('Đơn vị CSGT quản lý hệ thống giám sát, camera trên tuyến và trong đô thị phải bố trí cán bộ trực Trung tâm điều hành mấy giờ mỗi ngày?', 'Phải bố trí cán bộ trực 24/24 giờ để hệ thống hoạt động liên tục, thông suốt và thực hiện nhiệm vụ giám sát, phát hiện vi phạm.'),
66: ('Người điều khiển phương tiện đăng ký hoạt động trong Khu kinh tế cửa khẩu quốc tế tái phạm hành vi tại khoản 1 hoặc khoản 2 Điều 38 thì phương tiện bị xử lý gì?', 'Bị tịch thu phương tiện.'),
67: ('Đơn vị CSGT theo tuyến, địa bàn được phân công có trách nhiệm gì với dữ liệu từ công trình kiểm soát tải trọng xe?', 'Phối hợp tiếp nhận dữ liệu thu thập từ công trình kiểm soát tải trọng xe trên tuyến, địa bàn theo quy định để kiểm soát, phát hiện và xử lý vi phạm về trật tự, an toàn giao thông đường bộ, tải trọng xe và hành vi vi phạm khác.'),
68: ('Người lái xe gắn máy đăng ký hoạt động trong Khu kinh tế thương mại đặc biệt không có phù hiệu kiểm soát bị phạt bao nhiêu?', 'Phạt từ 500.000 đồng đến 1.000.000 đồng.'),
69: ('Dùng phù hiệu kiểm soát hết giá trị hoặc không do cơ quan có thẩm quyền cấp ở xe thuộc Điều 38 thì ngoài xử phạt còn xử lý phù hiệu ra sao?', 'Thu hồi phù hiệu đã hết giá trị sử dụng hoặc phù hiệu không do cơ quan có thẩm quyền cấp, đối với hành vi tại điểm b khoản 1 hoặc điểm b khoản 2 Điều 38.'),
70: ('Người điều khiển phương tiện vi phạm khoản 1 hoặc khoản 2 Điều 38, ngoài xử phạt còn phải đưa xe về đâu?', 'Buộc đưa phương tiện quay trở lại Khu kinh tế thương mại đặc biệt, Khu kinh tế cửa khẩu quốc tế.'),
}

# Multi-claim primaries; secondary scopes were already allocated to validation.
SECONDARY = {7: [1], 12: [20], 26: [28], 28: [26], 30: [32], 32: [30], 40: [42], 42: [40]}
# Exact sentence selection, preserving relevant condition and effect, never token truncation.
SELECT = {
33: 'b) Thông báo hình thức, mức xử phạt, biện pháp ngăn chặn, biện pháp trừ điểm giấy phép lái xe (theo mẫu số 02 ban hành kèm theo Thông tư này), biện pháp khác, kết quả thu thập được hành vi vi phạm bằng phương tiện, thiết bị kỹ thuật nghiệp vụ theo quy định;',
37: 'đ) Trả lại tang vật, phương tiện, giấy tờ bị tạm giữ, tước quyền sử dụng theo thủ tục hành chính cho người bị xử phạt.',
61: '3. Trong quá trình triển khai thực hiện Thông tư này, nếu có khó khăn, vướng mắc, Công an các đơn vị, địa phương báo cáo về Bộ Công an (qua Cục Cảnh sát giao thông) để có hướng dẫn kịp thời./.',
}

def main():
    # Filtering occurs before authoring; no test query/source bodies are emitted or consulted.
    slots = [s for s in load_jsonl(SLOTS) if s['split'] == 'validation']
    assert len(slots) == 70 and len({s['scope_id'] for s in slots}) == 70
    assert set(AUTHORED) == set(range(1, 71))
    tok = Tokenizer.from_file(str(TOKENIZER)); tok.no_truncation(); tok.no_padding()
    rows, bindings = [], []
    for i, s in enumerate(slots, 1):
        assert s['authoring_authorized'] is True
        query, answer = AUTHORED[i]
        evidence, facts = [], []
        for j in [i] + SECONDARY.get(i, []):
            e = slots[j-1]
            selected = SELECT.get(j, e['fact_quote'])
            assert selected in e['fact_quote']
            # Heading plus actual parent clause lead; duplicate leaf bodies omitted.
            parents = [normalized(w['raw_quote']) for w in e.get('parent_witnesses', [])]
            leads = [p for p in parents if p != normalized(e['raw_quote']) and p != e['fact_quote']]
            if not leads and parents:
                leads = parents[:1]
            passage = '\n'.join(dict.fromkeys([e['instrument_id']] + leads + [selected]))
            count = len(tok.encode(query, passage).ids)
            assert count <= 384, (i, j, count)
            evidence.append({'scope_id': e['scope_id'], 'scope_digest': digest(e),
                             'visible_passage': passage, 'visible_passage_sha256': sha_bytes(passage.encode()),
                             'query_passage_tokens': count, 'selected_fact_quote': selected,
                             'parent_quotes': leads, 'source_sha256': e['source_sha256'],
                             'source_md': e['source_md'], 'quote_sha256': e['quote_sha256']})
            fact = AUTHORED[j][1]
            # Secondary semantic facts are separate, not merged into a false conjunctive source.
            if j in (7,12,26,28,30,32,40,42):
                fact = {
                  7: 'Đơn vị có Giấy phép kinh doanh vận tải, trong đó có loại hình vận tải bằng xe bốn bánh có gắn động cơ, được dùng xe đó kinh doanh vận tải hàng hóa.',
                  12:'Tại điểm kiểm soát, cán bộ chọn vị trí an toàn, đưa gậy lên chỉ vào xe và thổi hồi còi dứt khoát, hướng dẫn dừng an toàn.',
                  26:'Người điều khiển phương tiện vi phạm khoản 1 Điều 25 bị trừ 02 điểm giấy phép lái xe.',
                  28:'Lái xe vệ sinh môi trường, ô tô chở phế thải không chạy đúng tuyến, phạm vi, thời gian quy định bị phạt 2.000.000 đến 3.000.000 đồng.',
                  30:'Lái ô tô cứu thương không lắp, dùng thiết bị giám sát hành trình không có tác dụng hoặc làm sai lệch dữ liệu bị phạt 3.000.000 đến 5.000.000 đồng.',
                  32:'Người thực hiện hành vi khoản 2 Điều 30 bị trừ 02 điểm giấy phép lái xe.',
                  40:'Hành khách mang hóa chất độc hại, chất dễ cháy, nổ, hàng nguy hiểm hoặc hàng cấm lưu thông trên xe chở khách bị phạt 1.000.000 đến 2.000.000 đồng.',
                  42:'Người thực hiện hành vi điểm a khoản 2 Điều 33 bị tịch thu hóa chất độc hại, chất dễ cháy, nổ, hàng nguy hiểm, hàng cấm lưu thông mang theo trên xe chở khách.',
                }[j]
            facts.append({'fact': fact, 'quote': selected, 'scope_id': e['scope_id'], 'context_quotes': leads})
        styles = ['direct', 'scenario', 'colloquial', 'resolved_followup']
        style = ('colloquial' if i in (3,19,20,29,35) else 'scenario' if i in (4,8,13,18,34,39,50,58,62,64) else 'resolved_followup' if i in (26,32,42,43,45,69,70) else 'direct')
        row = {'id': f'v3-val-{i:03d}', 'slot_number': i, 'primary_scope_id': s['scope_id'],
               'scope_digest': digest(s), 'split': 'validation', 'query': query, 'expected_answer': answer,
               'required_facts': facts, 'evidence_scope_ids': [e['scope_id'] for e in evidence],
               'positive_evidence': evidence, 'style': style, 'source_relative_only': True,
               'version_scope': {'kind':'source_relative', 'instrument_id':s['instrument_id'], 'source_sha256':s['source_sha256']},
               'current_law_certified': False, 'review_status':'PENDING', 'component_id':s['evaluation_component_id'],
               'authoring_limits':'Pinned source edition only; independent question/answer/fact/negative review still required.'}
        rows.append(row)
        bindings.append({'id':row['id'], 'scope_id':s['scope_id'], 'scope_digest':digest(s),
                         'source_sha256':s['source_sha256'], 'source_quote_sha256':s['quote_sha256'],
                         'review_receipt_digest':digest(s['review_receipt']), 'authored_row_digest':digest(row)})
    report = {'status':'AUTHORED_PENDING_INDEPENDENT_REVIEW', 'questions':len(rows),
              'primary_scopes':len({r['primary_scope_id'] for r in rows}),
              'multi_scope_rows':sum(len(r['evidence_scope_ids'])>1 for r in rows),
              'style_counts':dict(Counter(r['style'] for r in rows)),
              'max_query_passage_tokens':max(e['query_passage_tokens'] for r in rows for e in r['positive_evidence']),
              'silent_truncation':False, 'provider_calls':0, 'model_runs':0,
              'test_queries_read':0, 'train_queries_read':0, 'current_law_certified':False,
              'evaluation_authorized':False, 'model_training_authorized':False,
              'review_status':'PENDING', 'tokenizer_sha256':sha_bytes(TOKENIZER.read_bytes()),
              'source_review':'All 70 primary source bodies, parent leads and supplied supplementary context read; no external legal-current interpretation.'}
    write_stage(OUT, {'questions.jsonl':rows, 'source-bindings.jsonl':bindings, 'report.json':report},
                schema='train432-v3-validation-authoring-v1', inputs=[SLOTS, Path(__file__), TOKENIZER], passed=True)
    print(report)

if __name__ == '__main__':
    main()
