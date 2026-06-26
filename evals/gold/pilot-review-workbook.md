# Gold v2 pilot review workbook

> Technical precheck only. Completing checkboxes does not replace Human Approval.

## 1. `gqv2_ret_tt79_online_new_vehicle_registration`

- Question: Công dân Việt Nam làm thủ tục cấp mới đăng ký, biển số cho xe sản xuất, lắp ráp hoặc xe nhập khẩu bằng dịch vụ công trực tuyến toàn trình có phải đưa xe đến kiểm tra không, và cần đáp ứng điều kiện gì?
- Domain/reasoning/difficulty: `vehicle_registration` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Không phải đưa xe đến kiểm tra. Chủ xe phải dùng tài khoản định danh điện tử mức độ 2 để kê khai, nộp hồ sơ qua cổng dịch vụ công hoặc Ứng dụng định danh quốc gia. Khi nhận kết quả, chủ xe phải nộp giấy tờ chất lượng tương ứng của xe có dán bản chà số máy, số khung và đóng dấu giáp lai; nếu không có bản giấy thì nộp bản in từ hệ thống cơ sở dữ liệu điện tử theo quy định.

### Evidence precheck

- Fact overlap `0.933` — Chỉ áp dụng khi công dân Việt Nam cấp mới đăng ký, biển số cho xe sản xuất, lắp ráp hoặc xe nhập khẩu bằng dịch vụ công trực tuyến toàn trình. — support: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Fact overlap `1.000` — Chủ xe dùng tài khoản định danh điện tử mức độ 2, kê khai và nộp hồ sơ qua cổng dịch vụ công hoặc Ứng dụng định danh quốc gia, không phải đưa xe đến kiểm tra. — support: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Fact overlap `0.917` — Khi nhận kết quả, chủ xe phải nộp giấy tờ chất lượng tương ứng có dán bản chà số máy, số khung và đóng dấu giáp lai; nếu không có bản giấy thì nộp bản in từ hệ thống dữ liệu điện tử. — support: `TT-79-2024-BCA::dieu_6::khoan_3::0042`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 2. `gqv2_ret_tt79_partial_online_plate_issue`

- Question: Đăng ký xe trực tuyến một phần thì khi nào được cấp biển số?
- Domain/reasoning/difficulty: `vehicle_registration` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Đăng ký xe trực tuyến một phần được cấp biển số sau khi cán bộ đăng ký xe kiểm tra hồ sơ xe và kiểm tra thực tế xe bảo đảm hợp lệ. Nếu hợp lệ thì cấp biển số mới khi chủ xe chưa có biển số định danh hoặc biển số định danh đang đăng ký cho xe khác; cấp biển số định danh khi chủ xe có biển số định danh đã được thu hồi từ ngày 15/8/2023. Nếu hồ sơ hoặc xe không bảo đảm đúng quy định thì phải bổ sung, hoàn thiện theo phiếu hướng dẫn.

### Evidence precheck

- Fact overlap `0.909` — Điều kiện cấp biển số là cán bộ đăng ký xe đã kiểm tra hồ sơ xe và thực tế xe bảo đảm hợp lệ. — support: `TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098`
- Fact overlap `1.000` — Cấp biển số mới khi chủ xe chưa được cấp biển số định danh hoặc biển số định danh đang đăng ký cho xe khác. — support: `TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098`
- Fact overlap `1.000` — Cấp biển số định danh khi chủ xe có biển số định danh đã được thu hồi từ ngày 15/8/2023. — support: `TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098`
- Fact overlap `1.000` — Nếu hồ sơ xe hoặc xe không bảo đảm đúng quy định thì bổ sung, hoàn thiện hồ sơ theo hướng dẫn. — support: `TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 3. `gqv2_ret_tt79_registration_recall_procedure`

- Question: Khi làm thủ tục thu hồi chứng nhận đăng ký xe và biển số xe, chủ xe có thể kê khai ở đâu và phải làm gì tiếp theo?
- Domain/reasoning/difficulty: `vehicle_registration` / `single_hop` / `easy`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Chủ xe có thể kê khai trên cổng dịch vụ công rồi cung cấp mã hồ sơ đăng ký xe trực tuyến, hoặc kê khai giấy khai thu hồi theo mẫu ĐKX11 trực tiếp tại cơ quan đăng ký xe. Sau đó, chủ xe nộp hồ sơ thu hồi theo khoản 1 Điều 16 và nhận giấy hẹn trả kết quả chứng nhận thu hồi.

### Evidence precheck

- Fact overlap `0.923` — Có hai phương án kê khai: trên cổng dịch vụ công và cung cấp mã hồ sơ trực tuyến, hoặc kê khai mẫu ĐKX11 tại cơ quan đăng ký xe. — support: `TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116`
- Fact overlap `1.000` — Chủ xe nộp hồ sơ thu hồi theo khoản 1 Điều 16 và nhận giấy hẹn trả kết quả chứng nhận thu hồi. — support: `TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `cross_reference_not_self_contained`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 4. `gqv2_ret_tt65_scope_restore_points`

- Question: Thông tư 65 quy định việc gì liên quan đến người bị trừ hết điểm giấy phép lái xe?
- Domain/reasoning/difficulty: `license_points_recovery` / `single_hop` / `easy`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: quy định kiểm tra kiến thức pháp luật về trật tự, an toàn giao thông đường bộ đối với người có giấy phép lái xe bị trừ hết điểm để được phục hồi điểm giấy phép lái xe

### Evidence precheck

- Fact overlap `1.000` — quy định kiểm tra kiến thức pháp luật về trật tự, an toàn giao thông đường bộ đối với người có giấy phép lái xe bị trừ hết điểm để được phục hồi điểm giấy phép lái xe — support: `TT-65-2024-BCA::dieu_1::0002`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 5. `gqv2_ret_tt65_motorbike_restore_points`

- Question: Người có GPLX mô tô bị trừ hết điểm cần đạt nội dung nào để được phục hồi điểm, và ngưỡng đạt lý thuyết tương ứng với hạng A1 hoặc hạng A/B1 là bao nhiêu?
- Domain/reasoning/difficulty: `license_points_recovery` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: GPLX mô tô bị trừ hết điểm được phục hồi khi có kết quả kiểm tra lý thuyết kiến thức pháp luật đạt yêu cầu. Với hạng A1, bài lý thuyết 25 câu trong 19 phút, đạt từ 21/25 điểm trở lên và không sai câu điểm liệt. Với hạng A hoặc B1, bài lý thuyết 25 câu trong 19 phút, đạt từ 23/25 điểm trở lên và không sai câu điểm liệt.

### Evidence precheck

- Fact overlap `0.960` — GPLX mô tô bị trừ hết điểm được phục hồi khi có kết quả kiểm tra lý thuyết kiến thức pháp luật đạt yêu cầu. — support: `TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029`
- Fact overlap `1.000` — Hạng A1 làm bài 25 câu trong 19 phút, đạt từ 21/25 điểm trở lên và không sai câu điểm liệt. — support: `TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022`
- Fact overlap `1.000` — Hạng A, B1 làm bài 25 câu trong 19 phút, đạt từ 23/25 điểm trở lên và không sai câu điểm liệt. — support: `TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `missing_forbidden_claim`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 6. `gqv2_ret_tt65_car_restore_points`

- Question: GPLX ô tô bị trừ hết điểm phải đạt những nội dung kiểm tra nào để phục hồi điểm, và các mốc đạt lý thuyết/mô phỏng được quy định ra sao?
- Domain/reasoning/difficulty: `license_points_recovery` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: GPLX ô tô bị trừ hết điểm phải đạt cả 02 nội dung: kiểm tra lý thuyết kiến thức pháp luật và kiểm tra kiến thức pháp luật theo mô phỏng. Lý thuyết: hạng B đạt từ 27/30; C1 đạt từ 32/35; C đạt từ 36/40; D1, D2, D, BE, C1E, CE, D1E, D2E, DE đạt từ 41/45; các trường hợp đều không được sai câu điểm liệt. Mô phỏng gồm 10 câu, tối đa 50 điểm, đạt từ 35/50 điểm trở lên.

### Evidence precheck

- Fact overlap `0.900` — GPLX ô tô bị trừ hết điểm phải đạt cả lý thuyết kiến thức pháp luật và kiến thức pháp luật theo mô phỏng. — support: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`
- Fact overlap `1.000` — Hạng B đạt lý thuyết từ 27/30 điểm trở lên và không sai câu điểm liệt. — support: `TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024`
- Fact overlap `1.000` — Hạng C1 đạt lý thuyết từ 32/35 điểm trở lên và không sai câu điểm liệt. — support: `TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025`
- Fact overlap `1.000` — Hạng C đạt lý thuyết từ 36/40 điểm trở lên và không sai câu điểm liệt. — support: `TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026`
- Fact overlap `0.880` — Các hạng D1, D2, D, BE, C1E, CE, D1E, D2E, DE đạt lý thuyết từ 41/45 điểm trở lên và không sai câu điểm liệt. — support: `TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027`
- Fact overlap `0.938` — Bài mô phỏng gồm 10 câu, tối đa 50 điểm và đạt từ 35/50 điểm trở lên. — support: `TT-65-2024-BCA::dieu_6::khoan_4::0028`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `missing_forbidden_claim`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 7. `gqv2_ret_nd168_alcohol_over_80`

- Question: Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô có nồng độ cồn vượt quá 80 miligam/100 mililít máu hoặc vượt quá 0,4 miligam/1 lít khí thở bị phạt tiền bao nhiêu?
- Domain/reasoning/difficulty: `sanctions` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Người điều khiển xe ô tô thực hiện hành vi này bị phạt tiền từ 30.000.000 đồng đến 40.000.000 đồng.

### Evidence precheck

- Fact overlap `0.905` — Ngưỡng vi phạm là nồng độ cồn vượt quá 80 miligam/100 mililít máu hoặc vượt quá 0,4 miligam/1 lít khí thở. — support: `ND-168-2024::dieu_6::khoan_11::diem_a::0115`
- Fact overlap `0.833` — Mức phạt tiền đối với người điều khiển xe ô tô là từ 30.000.000 đồng đến 40.000.000 đồng. — support: `ND-168-2024::dieu_6::khoan_11::diem_a::0115`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 8. `gqv2_ret_nd168_refuse_alcohol_test`

- Question: Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô không chấp hành yêu cầu kiểm tra nồng độ cồn của người thi hành công vụ bị phạt tiền bao nhiêu?
- Domain/reasoning/difficulty: `sanctions` / `single_hop` / `easy`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Người điều khiển xe ô tô không chấp hành yêu cầu kiểm tra nồng độ cồn của người thi hành công vụ bị phạt tiền từ 30.000.000 đồng đến 40.000.000 đồng.

### Evidence precheck

- Fact overlap `0.850` — Hành vi bị xử phạt là không chấp hành yêu cầu kiểm tra nồng độ cồn của người thi hành công vụ. — support: `ND-168-2024::dieu_6::khoan_11::diem_b::0116`
- Fact overlap `0.833` — Mức phạt tiền đối với người điều khiển xe ô tô là từ 30.000.000 đồng đến 40.000.000 đồng. — support: `ND-168-2024::dieu_6::khoan_11::diem_b::0116`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 9. `gqv2_ret_nd168_speed_20_to_35`

- Question: Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô chạy quá tốc độ quy định trên 20 km/h đến 35 km/h bị phạt tiền bao nhiêu?
- Domain/reasoning/difficulty: `sanctions` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Người điều khiển xe ô tô chạy quá tốc độ quy định trên 20 km/h đến 35 km/h bị phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng.

### Evidence precheck

- Fact overlap `0.895` — Hành vi là điều khiển xe ô tô chạy quá tốc độ quy định trên 20 km/h đến 35 km/h. — support: `ND-168-2024::dieu_6::khoan_6::diem_a::0103`
- Fact overlap `0.800` — Mức phạt tiền là từ 6.000.000 đồng đến 8.000.000 đồng. — support: `ND-168-2024::dieu_6::khoan_6::diem_a::0103`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 10. `gqv2_ret_tt47_motorbike_emission_over_5_years`

- Question: Đối với xe mô tô, xe gắn máy có thời gian tính từ năm sản xuất trên 05 năm, chủ xe phải thực hiện kiểm định khí thải ở đâu và được xuất trình một trong những giấy tờ nào?
- Domain/reasoning/difficulty: `inspection` / `single_hop` / `hard`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Chủ xe mô tô, xe gắn máy có thời gian tính từ năm sản xuất trên 05 năm phải mang xe đến cơ sở đăng kiểm để kiểm định khí thải. Chủ xe xuất trình một trong các giấy tờ: bản chính chứng nhận đăng ký xe; bản sao có chứng thực hoặc bản sao điện tử được chứng thực từ bản chính chứng nhận đăng ký xe; hoặc bản chính giấy hẹn cấp chứng nhận đăng ký xe. Nếu nộp hồ sơ trực tiếp, cơ sở đăng kiểm kiểm định ngay trong ngày nhận đủ hồ sơ. Nếu nộp qua hệ thống trực tuyến, cơ sở đăng kiểm xác nhận lịch hẹn, thông báo thời gian kiểm định và khi chủ xe đưa xe đến thì thực hiện theo quy trình trực tiếp.

### Evidence precheck

- Fact overlap `1.000` — Xe mô tô, xe gắn máy trên 05 năm tính từ năm sản xuất phải mang đến cơ sở đăng kiểm để kiểm định khí thải. — support: `TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227`
- Fact overlap `0.913` — Chủ xe xuất trình một trong ba loại giấy tờ: bản chính chứng nhận đăng ký xe; bản sao chứng thực hoặc bản sao điện tử chứng thực; hoặc bản chính giấy hẹn cấp chứng nhận đăng ký xe. — support: `TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227`
- Fact overlap `1.000` — Nộp hồ sơ trực tiếp thì cơ sở đăng kiểm kiểm định khí thải ngay trong ngày nhận đủ hồ sơ. — support: `TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227`
- Fact overlap `1.000` — Nộp hồ sơ trực tuyến thì cơ sở đăng kiểm xác nhận lịch hẹn, thông báo thời gian và khi chủ xe đưa xe đến thì thực hiện theo quy định tại điểm a. — support: `TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `unnatural_question_wording`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 11. `gqv2_ret_law_ttatgtdb_stop_vehicle_definition`

- Question: Dừng xe được định nghĩa thế nào và người lái phải tuân thủ điều gì khi dừng xe theo Luật Trật tự, an toàn giao thông đường bộ?
- Domain/reasoning/difficulty: `traffic_rules` / `single_hop` / `easy`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Dừng xe là trạng thái đứng yên tạm thời của xe trong khoảng thời gian cần thiết đủ để cho người lên, xuống xe, xếp dỡ hàng hóa, kiểm tra kỹ thuật xe hoặc thực hiện hoạt động khác. Khi dừng xe không được tắt máy và không được rời vị trí lái, trừ khi rời vị trí lái để đóng, mở cửa xe, xếp dỡ hàng hóa hoặc kiểm tra kỹ thuật xe; trong các trường hợp đó phải sử dụng phanh đỗ xe hoặc thực hiện biện pháp an toàn khác.

### Evidence precheck

- Fact overlap `1.000` — Dừng xe là trạng thái đứng yên tạm thời trong khoảng thời gian cần thiết để người lên, xuống xe, xếp dỡ hàng hóa, kiểm tra kỹ thuật xe hoặc thực hiện hoạt động khác. — support: `LAW-TTATGTDB-2024::dieu_18::khoan_1::0180`
- Fact overlap `0.800` — Khi dừng xe không được tắt máy và không được rời vị trí lái, trừ các trường hợp được luật liệt kê và phải có biện pháp an toàn. — support: `LAW-TTATGTDB-2024::dieu_18::khoan_1::0180`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `broad_obligation_wording`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 12. `gqv2_ret_law_ttatgtdb_tunnel_stop`

- Question: Khi gặp sự cố kỹ thuật hoặc trường hợp bất khả kháng buộc phải dừng xe trong hầm đường bộ, người lái phải làm gì?
- Domain/reasoning/difficulty: `traffic_rules` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Phải đưa xe vào vị trí dừng, đỗ xe khẩn cấp. Nếu xe không thể di chuyển, phải bật đèn khẩn cấp; đặt biển hoặc đèn cảnh báo phía sau xe ở khoảng cách bảo đảm an toàn; đồng thời nhanh chóng báo cho lực lượng Cảnh sát giao thông phụ trách tuyến hoặc cơ quan quản lý hầm đường bộ.

### Evidence precheck

- Fact overlap `1.000` — Phải đưa xe vào vị trí dừng, đỗ xe khẩn cấp. — support: `LAW-TTATGTDB-2024::dieu_26::khoan_2::0015`
- Fact overlap `1.000` — Nếu không di chuyển được, phải bật đèn khẩn cấp và đặt biển hoặc đèn cảnh báo phía sau xe ở khoảng cách bảo đảm an toàn. — support: `LAW-TTATGTDB-2024::dieu_26::khoan_2::0015`
- Fact overlap `0.882` — Phải nhanh chóng báo cho Cảnh sát giao thông phụ trách tuyến hoặc cơ quan quản lý hầm. — support: `LAW-TTATGTDB-2024::dieu_26::khoan_2::0015`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 13. `gqv2_ret_law_ttatgtdb_priority_vehicles`

- Question: Theo Luật Trật tự, an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?
- Domain/reasoning/difficulty: `traffic_rules` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Xe ưu tiên gồm: xe chữa cháy của Cảnh sát phòng cháy, chữa cháy và cứu nạn, cứu hộ; xe chữa cháy của lực lượng khác được huy động làm nhiệm vụ chữa cháy; xe của lực lượng quân sự, công an và kiểm sát làm nhiệm vụ khẩn cấp; đoàn xe có xe Cảnh sát giao thông dẫn đường; xe cứu thương làm nhiệm vụ cấp cứu; xe hộ đê làm nhiệm vụ; xe làm nhiệm vụ cứu nạn, cứu hộ, khắc phục sự cố thiên tai, dịch bệnh hoặc làm nhiệm vụ trong tình trạng khẩn cấp; và đoàn xe tang.

### Evidence precheck

- Fact overlap `0.950` — Xe chữa cháy của Cảnh sát PCCC và cứu nạn, cứu hộ; xe chữa cháy của lực lượng khác được huy động làm nhiệm vụ chữa cháy. — support: `LAW-TTATGTDB-2024::dieu_27::khoan_1::0018`
- Fact overlap `1.000` — Xe quân sự, công an, kiểm sát làm nhiệm vụ khẩn cấp và đoàn xe có Cảnh sát giao thông dẫn đường. — support: `LAW-TTATGTDB-2024::dieu_27::khoan_1::0018`
- Fact overlap `0.850` — Xe cứu thương cấp cứu, xe hộ đê, xe cứu nạn cứu hộ hoặc khắc phục thiên tai dịch bệnh và đoàn xe tang thuộc danh sách. — support: `LAW-TTATGTDB-2024::dieu_27::khoan_1::0018`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `benchmark_language`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 14. `gqv2_ret_law_duongbo_road_components`

- Question: Theo Luật Đường bộ, đường bộ bao gồm những gì?
- Domain/reasoning/difficulty: `road_infrastructure` / `single_hop` / `easy`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Đường bộ bao gồm: đường, cầu đường bộ, cống đường bộ, hầm đường bộ, bến phà đường bộ, cầu phao đường bộ, đường cứu nạn và các công trình phụ trợ gắn liền với đường bộ

### Evidence precheck

- Fact overlap `1.000` — Đường bộ bao gồm: đường, cầu đường bộ, cống đường bộ, hầm đường bộ, bến phà đường bộ, cầu phao đường bộ, đường cứu nạn và các công trình phụ trợ gắn liền với đường bộ — support: `LAW-DUONGBO-2024::dieu_2::khoan_2::0005`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 15. `gqv2_ret_law_duongbo_infrastructure_protection`

- Question: Người quản lý, sử dụng đường bộ phải làm gì khi phát hiện công trình hư hỏng có nguy cơ mất an toàn?
- Domain/reasoning/difficulty: `road_infrastructure` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: trường hợp phát hiện công trình bị hư hỏng, nguy cơ gây ra sự cố công trình, nguy cơ mất an toàn giao thông đường bộ thì phải xử lý, sửa chữa, khắc phục kịp thời

### Evidence precheck

- Fact overlap `1.000` — trường hợp phát hiện công trình bị hư hỏng, nguy cơ gây ra sự cố công trình, nguy cơ mất an toàn giao thông đường bộ thì phải xử lý, sửa chữa, khắc phục kịp thời — support: `LAW-DUONGBO-2024::dieu_21::khoan_3::diem_c::0207`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 16. `gqv2_ret_law_duongbo_maintenance_actions`

- Question: Theo khoản 1 Điều 35 Luật Đường bộ, bảo trì kết cấu hạ tầng đường bộ bao gồm những nhóm công việc nào?
- Domain/reasoning/difficulty: `road_infrastructure` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Bảo trì kết cấu hạ tầng đường bộ là tập hợp công việc nhằm bảo đảm và duy trì hoạt động bình thường, an toàn của kết cấu hạ tầng trong quá trình vận hành, khai thác, sử dụng; gồm bảo dưỡng; sửa chữa; và kiểm tra, quan trắc, kiểm định chất lượng, đánh giá an toàn kết cấu hạ tầng đường bộ.

### Evidence precheck

- Fact overlap `1.000` — Bảo trì nhằm bảo đảm và duy trì hoạt động bình thường, an toàn của kết cấu hạ tầng đường bộ. — support: `LAW-DUONGBO-2024::dieu_35::khoan_1::diem_a::0369, LAW-DUONGBO-2024::dieu_35::khoan_1::diem_b::0370, LAW-DUONGBO-2024::dieu_35::khoan_1::diem_c::0371`
- Fact overlap `1.000` — Bảo trì gồm bảo dưỡng và sửa chữa kết cấu hạ tầng đường bộ. — support: `LAW-DUONGBO-2024::dieu_35::khoan_1::diem_a::0369, LAW-DUONGBO-2024::dieu_35::khoan_1::diem_b::0370`
- Fact overlap `0.938` — Bảo trì còn gồm kiểm tra, quan trắc, kiểm định chất lượng và đánh giá an toàn. — support: `LAW-DUONGBO-2024::dieu_35::khoan_1::diem_c::0371`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 17. `gqv2_rag_tt79_online_registration_no_vehicle_check`

- Question: Khi công dân Việt Nam đăng ký xe mới trực tuyến toàn trình, lúc nhận kết quả phải nộp giấy tờ chất lượng nào cho xe sản xuất lắp ráp và xe nhập khẩu; nếu không có bản giấy thì xử lý ra sao?
- Domain/reasoning/difficulty: `vehicle_registration` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Khi nhận kết quả, chủ xe phải nộp giấy tờ chất lượng tương ứng có dán bản chà số máy, số khung và đóng dấu giáp lai: với xe sản xuất, lắp ráp là phiếu kiểm tra chất lượng xuất xưởng; với xe nhập khẩu là giấy chứng nhận chất lượng an toàn kỹ thuật và bảo vệ môi trường xe nhập khẩu hoặc thông báo miễn kiểm tra chất lượng an toàn kỹ thuật và bảo vệ môi trường xe nhập khẩu. Nếu không có bản giấy thì nộp bản in từ hệ thống cơ sở dữ liệu điện tử theo quy định.

### Evidence precheck

- Fact overlap `0.879` — Câu hỏi chỉ áp dụng cho trường hợp công dân Việt Nam cấp mới đăng ký, biển số xe sản xuất, lắp ráp hoặc xe nhập khẩu bằng dịch vụ công trực tuyến toàn trình. — support: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Fact overlap `1.000` — Với xe sản xuất, lắp ráp, khi nhận kết quả phải nộp phiếu kiểm tra chất lượng xuất xưởng có dán bản chà số máy, số khung và đóng dấu giáp lai của cơ sở sản xuất xe. — support: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Fact overlap `1.000` — Với xe nhập khẩu, khi nhận kết quả phải nộp giấy chứng nhận chất lượng an toàn kỹ thuật và bảo vệ môi trường xe nhập khẩu hoặc thông báo miễn kiểm tra chất lượng an toàn kỹ thuật và bảo vệ môi trường xe nhập khẩu, có dán bản chà số máy, số khung và đóng dấu giáp lai của đơn vị nhập khẩu xe. — support: `TT-79-2024-BCA::dieu_6::khoan_3::0042`
- Fact overlap `0.833` — Nếu không có bản giấy thì nộp bản in từ hệ thống cơ sở dữ liệu điện tử theo quy định. — support: `TT-79-2024-BCA::dieu_6::khoan_3::0042`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 18. `gqv2_rag_tt65_motorbike_restore_points`

- Question: Người có GPLX hạng A1 bị trừ hết điểm đạt 21/25 điểm lý thuyết nhưng trả lời sai câu điểm liệt thì đã đủ điều kiện phục hồi điểm chưa?
- Domain/reasoning/difficulty: `license_points_recovery` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Chưa đủ điều kiện. GPLX mô tô bị trừ hết điểm được phục hồi khi có kết quả kiểm tra lý thuyết kiến thức pháp luật đạt yêu cầu. Với hạng A1, dù đạt từ 21/25 điểm trở lên, nếu trả lời sai câu điểm liệt thì kết quả không đạt yêu cầu, nên chưa thể phục hồi điểm theo căn cứ này.

### Evidence precheck

- Fact overlap `0.960` — GPLX mô tô bị trừ hết điểm được phục hồi khi có kết quả kiểm tra lý thuyết kiến thức pháp luật đạt yêu cầu. — support: `TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029`
- Fact overlap `0.857` — Hạng A1 đạt từ 21/25 điểm trở lên mới đạt yêu cầu về điểm số. — support: `TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022`
- Fact overlap `0.889` — Nếu đạt từ 21/25 điểm trở lên nhưng trả lời sai câu điểm liệt thì vẫn không đạt yêu cầu. — support: `TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 19. `gqv2_rag_tt65_car_restore_points`

- Question: GPLX ô tô bị trừ hết điểm: nếu người dự kiểm tra đạt lý thuyết nhưng không đạt phần mô phỏng thì kết quả lý thuyết có được bảo lưu không, và bao lâu?
- Domain/reasoning/difficulty: `license_points_recovery` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Có. Đối với GPLX ô tô bị trừ hết điểm, người dự kiểm tra phải đạt cả lý thuyết và mô phỏng. Nếu kết quả lý thuyết đạt yêu cầu nhưng phần mô phỏng không đạt, kết quả lý thuyết được bảo lưu trong thời gian 01 năm kể từ ngày kiểm tra có kết quả đạt yêu cầu.

### Evidence precheck

- Fact overlap `0.926` — GPLX ô tô bị trừ hết điểm chỉ được phục hồi khi đạt cả 02 nội dung: lý thuyết kiến thức pháp luật và kiến thức pháp luật theo mô phỏng. — support: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`
- Fact overlap `0.929` — Nếu lý thuyết đạt nhưng mô phỏng không đạt thì được bảo lưu kết quả lý thuyết. — support: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`
- Fact overlap `1.000` — Thời gian bảo lưu là 01 năm kể từ ngày kiểm tra có kết quả đạt yêu cầu. — support: `TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:

## 20. `gqv2_rag_nd168_alcohol_over_80_penalty`

- Question: Nếu người lái ô tô có nồng độ cồn đúng bằng 80 mg/100 ml máu, có thể áp dụng ngay mức phạt của điểm a khoản 11 Điều 6 Nghị định 168/2024/NĐ-CP cho ngưỡng vượt quá 80 mg/100 ml không?
- Domain/reasoning/difficulty: `sanctions` / `single_hop` / `medium`
- Answerable: `True`; as-of: `2026-06-24`
- Expected answer: Không thể kết luận áp dụng mức phạt của điểm a khoản 11 chỉ từ dữ kiện đúng bằng 80 mg/100 ml máu. Căn cứ này áp dụng cho trường hợp nồng độ cồn vượt quá 80 mg/100 ml máu hoặc vượt quá 0,4 mg/l khí thở; mức phạt trong trường hợp đó là từ 30.000.000 đồng đến 40.000.000 đồng.

### Evidence precheck

- Fact overlap `0.565` — Điểm a khoản 11 Điều 6 áp dụng cho ngưỡng vượt quá 80 mg/100 ml máu hoặc vượt quá 0,4 mg/l khí thở. — support: `ND-168-2024::dieu_6::khoan_11::diem_a::0115`
- Fact overlap `0.667` — Mức phạt tiền của ngưỡng vượt quá này là từ 30.000.000 đồng đến 40.000.000 đồng. — support: `ND-168-2024::dieu_6::khoan_11::diem_a::0115`
- Fact overlap `0.357` — Dữ kiện đúng bằng 80 mg/100 ml máu không phải là dữ kiện vượt quá 80 mg/100 ml máu. — support: `ND-168-2024::dieu_6::khoan_11::diem_a::0115`

### A3 Devil's Advocate

- [ ] Không có cách hiểu thứ hai nguy hiểm.
- [ ] Không thiếu chủ thể, điều kiện, ngoại lệ hoặc mốc thời gian.
- [ ] Không lộ đáp án/căn cứ bất thường.
- [ ] Forbidden claims bao phủ lỗi chính.
- Verdict: `passed`
- Issues: `none`

### A4 Source Doublecheck

- [ ] Từng claim có exact source.
- [ ] Đã đọc chunk lân cận và ngoại lệ.
- [ ] Hiệu lực đúng tại as_of_date.
- [ ] Multi-hop có đủ supporting documents.
- Verdict: `passed`
- Issues: `none`

### Human Approval

- Reviewer: `pending`
- Verdict: `pending`
- Notes:
