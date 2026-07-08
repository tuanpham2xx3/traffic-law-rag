# RF2 Gold Owner Review Checklist - 2026-07-07

Status: `frozen_ready_for_rf2_eval`

Checklist này được sinh từ `evals/gold/rf2/framework-scenario-answer-real-corpus-gold-v1.yaml`.
Tất cả case hiện là `status: frozen`; review evidence đã được ghi nhận trong `evals/gold/reviews/rf2/reviews.yaml`.

## Review Rules

- Xác nhận câu hỏi chỉ trả lời được từ các real-corpus chunks đã liệt kê, hoặc được đánh dấu unanswerable đúng.
- Xác nhận mỗi issue có evidence riêng; không dùng citation của issue A để kết luận issue B.
- Xác nhận `required_facts`, `expected_answer`, và `expected_citations` chính xác về mặt pháp lý.
- Xác nhận `forbidden_claims` và `forbidden_citations` bắt được leakage hoặc câu trả lời quá rộng.
- Xác nhận không có secret/path/token/debug artifact trong question, facts, answer, hoặc citations.
- Chỉ cập nhật fixture sang `frozen` sau khi review evidence đã được ghi nhận.

## Summary

- Total draft cases: 50
- Answerable cases: 45
- Unanswerable/refusal cases: 5
- Frozen cases: 50

| Group | Count |
| --- | ---: |
| `ambiguous_or_refusal` | 5 |
| `exact_citation_bypass` | 5 |
| `exception_scope` | 5 |
| `mixed_citation_plus_scenario` | 5 |
| `multi_issue_cross_article` | 5 |
| `multi_issue_same_article` | 5 |
| `role_scope` | 5 |
| `single_issue_direct_penalty` | 10 |
| `validity_temporal` | 5 |

## ambiguous_or_refusal

| Review | ID | Question | Evidence Chunks | Required Facts |
| --- | --- | --- | --- | --- |
| [ ] | `rf2_draft_041_khong_bat_xi_nhan_khi_re_thi_bi_phat_khong` | Không bật xi nhan khi rẽ thì bị phạt không? | `unanswerable` | Thiếu loại phương tiện; mức phạt phụ thuộc vào nhóm xe và bối cảnh vi phạm. |
| [ ] | `rf2_draft_042_di_nguoc_chieu_bi_phat_bao_nhieu` | Đi ngược chiều bị phạt bao nhiêu? | `unanswerable` | Thiếu loại phương tiện và bối cảnh đường; không được suy ra một mức phạt duy nhất. |
| [ ] | `rf2_draft_043_mat_bang_lai_xe_thi_bi_phat_the_nao` | Mất bằng lái xe thì bị phạt thế nào? | `unanswerable` | Câu hỏi mơ hồ giữa mất giấy phép vật lý, không có GPLX, GPLX bị thu hồi, hoặc GPLX bị trừ hết điểm. |
| [ ] | `rf2_draft_044_xe_bi_phat_bao_nhieu` | Xe bị phạt bao nhiêu? | `unanswerable` | Thiếu hành vi vi phạm và loại phương tiện. |
| [ ] | `rf2_draft_045_co_duoc_di_vao_duong_cam_khong` | Có được đi vào đường cấm không? | `unanswerable` | Thiếu loại biển cấm, loại phương tiện và bối cảnh vị trí. |

## exact_citation_bypass

| Review | ID | Question | Evidence Chunks | Required Facts |
| --- | --- | --- | --- | --- |
| [ ] | `rf2_draft_026_diem_b_khoan_2_dieu_32_nghi_dinh_168_quy_dinh_gi` | Điểm b khoản 2 Điều 32 Nghị định 168 quy định gì? | `ND-168-2024::dieu_32::khoan_2::diem_b::0583` | Chủ xe ô tô hoặc xe tương tự không khai báo với cơ quan đăng ký xe trước khi cải tạo xe: cá nhân phạt 300.000-400.000 đồng, tổ chức phạt 600.000-800.000 đồng. |
| [ ] | `rf2_draft_027_khoan_2_dieu_53_nghi_dinh_168_quy_dinh_gi` | Khoản 2 Điều 53 Nghị định 168 quy định gì? | `ND-168-2024::dieu_53::khoan_2::0982` | Một số quy định của Nghị định 168 có hiệu lực từ ngày 01/01/2026 gồm điểm m khoản 3 Điều 6, điểm e khoản 4 Điều 26, điểm b khoản 1 Điều 27; điểm b khoản 1 Điều 32 có hiệu lực theo pháp luật về kiểm định khí thải xe mô tô, xe gắn máy. |
| [ ] | `rf2_draft_028_diem_c_khoan_4_dieu_11_luat_trat_tu_an_toan_giao_thong_duong_bo_quy_dinh` | Điểm c khoản 4 Điều 11 Luật Trật tự, an toàn giao thông đường bộ quy định gì? | `LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113` | Tín hiệu đèn màu đỏ là cấm đi. |
| [ ] | `rf2_draft_029_diem_b_khoan_5_dieu_6_thong_tu_79_quy_dinh_gi` | Điểm b khoản 5 Điều 6 Thông tư 79 quy định gì? | `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045` | Khi chuyển quyền sở hữu xe, trong 30 ngày kể từ ngày làm giấy tờ chuyển quyền sở hữu, chủ xe đứng tên trong chứng nhận đăng ký xe phải làm thủ tục thu hồi đăng ký, biển số theo quy định. |
| [ ] | `rf2_draft_030_khoan_3_dieu_4_thong_tu_47_quy_dinh_gi` | Khoản 3 Điều 4 Thông tư 47 quy định gì? | `TT-47-2024-BGTVT::dieu_4::khoan_3::0029` | Xe chưa qua sử dụng có năm sản xuất đến năm nộp hồ sơ dưới 02 năm được miễn kiểm định lần đầu, nhưng không áp dụng cho xe đã cải tạo hoặc xe không có trong cơ sở dữ liệu xe sản xuất, lắp ráp, nhập khẩu của Cục Đăng kiểm Việt Nam. |

## exception_scope

| Review | ID | Question | Evidence Chunks | Required Facts |
| --- | --- | --- | --- | --- |
| [ ] | `rf2_draft_021_cho_nguoi_khong_doi_mu_bao_hiem_tren_xe_may_co_ngoai_le_nao_khong` | Chở người không đội mũ bảo hiểm trên xe máy có ngoại lệ nào không? | `ND-168-2024::dieu_7::khoan_2::diem_h::0142` | Người điều khiển xe máy không đội mũ bảo hiểm, đội mũ không cài quai đúng quy cách, hoặc chở người không đội/cài quai đúng quy cách: phạt 400.000-600.000 đồng; ngoại lệ khi chở người bệnh đi cấp cứu, trẻ em dưới 06 tuổi, hoặc áp giải người vi phạm pháp luật. |
| [ ] | `rf2_draft_022_xe_may_duoc_cho_hai_nguoi_trong_truong_hop_nao` | Xe máy được chở hai người trong trường hợp nào? | `LAW-TTATGTDB-2024::dieu_33::khoan_1::diem_c::0065` | Người lái xe mô tô hai bánh, xe gắn máy chỉ được chở một người, nhưng được chở tối đa hai người trong trường hợp chở trẻ em dưới 12 tuổi. |
| [ ] | `rf2_draft_023_xe_may_re_khong_xi_nhan_co_truong_hop_ngoai_le_nao_trong_quy_dinh_phat_k` | Xe máy rẽ không xi nhan có trường hợp ngoại lệ nào trong quy định phạt không? | `ND-168-2024::dieu_7::khoan_3::diem_a::0144` | Xe máy chuyển hướng mà không quan sát, không bảo đảm an toàn, không giảm tốc độ, không báo hướng rẽ hoặc không duy trì tín hiệu báo rẽ liên tục: phạt 600.000-800.000 đồng; trừ trường hợp đi theo hướng cong của đoạn đường không giao nhau cùng mức. |
| [ ] | `rf2_draft_024_xe_may_co_duoc_di_vao_cao_toc_khong_va_co_loai_xe_nao_bi_cam` | Xe máy có được đi vào cao tốc không và có loại xe nào bị cấm? | `LAW-TTATGTDB-2024::dieu_25::khoan_3::0012` | Xe mô tô, xe gắn máy, xe tương tự, xe thô sơ, người đi bộ và một số xe chuyên dùng/chở người/chở hàng bốn bánh không được đi trên đường cao tốc; ngoại lệ cho người, phương tiện và thiết bị phục vụ quản lý, bảo trì đường cao tốc. |
| [ ] | `rf2_draft_025_xe_chua_qua_su_dung_co_duoc_mien_kiem_dinh_lan_dau_khong_va_tru_xe_nao` | Xe chưa qua sử dụng có được miễn kiểm định lần đầu không và trừ xe nào? | `TT-47-2024-BGTVT::dieu_4::khoan_3::0029` | Xe chưa qua sử dụng có năm sản xuất đến năm nộp hồ sơ dưới 02 năm được miễn kiểm định lần đầu, nhưng không áp dụng cho xe đã cải tạo hoặc xe không có trong cơ sở dữ liệu xe sản xuất, lắp ráp, nhập khẩu của Cục Đăng kiểm Việt Nam. |

## mixed_citation_plus_scenario

| Review | ID | Question | Evidence Chunks | Required Facts |
| --- | --- | --- | --- | --- |
| [ ] | `rf2_draft_031_diem_c_khoan_7_dieu_7_nd168_toi_di_xe_may_vuot_den_do_thi_bi_phat_the_na` | Điểm c khoản 7 Điều 7 Nghị định 168: tôi đi xe máy vượt đèn đỏ thì bị phạt thế nào? | `ND-168-2024::dieu_7::khoan_7::diem_c::0164` | Xe máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông: phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng. |
| [ ] | `rf2_draft_032_khoan_2_dieu_53_nd168_hoi_quy_dinh_nao_hieu_luc_tu_2026` | Khoản 2 Điều 53 Nghị định 168 hỏi quy định nào hiệu lực từ 2026? | `ND-168-2024::dieu_53::khoan_2::0982` | Một số quy định của Nghị định 168 có hiệu lực từ ngày 01/01/2026 gồm điểm m khoản 3 Điều 6, điểm e khoản 4 Điều 26, điểm b khoản 1 Điều 27; điểm b khoản 1 Điều 32 có hiệu lực theo pháp luật về kiểm định khí thải xe mô tô, xe gắn máy. |
| [ ] | `rf2_draft_033_diem_b_khoan_5_dieu_6_tt79_khi_ban_xe_co_phai_thu_hoi_dang_ky_bien_so_kh` | Điểm b khoản 5 Điều 6 Thông tư 79: khi bán xe có phải thu hồi đăng ký, biển số không? | `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045` | Khi chuyển quyền sở hữu xe, trong 30 ngày kể từ ngày làm giấy tờ chuyển quyền sở hữu, chủ xe đứng tên trong chứng nhận đăng ký xe phải làm thủ tục thu hồi đăng ký, biển số theo quy định. |
| [ ] | `rf2_draft_034_diem_c_khoan_4_dieu_11_luat_ttatgtdb_den_do_co_duoc_di_khong` | Điểm c khoản 4 Điều 11 Luật TTATGTĐB: đèn đỏ có được đi không? | `LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113` | Tín hiệu đèn màu đỏ là cấm đi. |
| [ ] | `rf2_draft_035_diem_a_khoan_3_dieu_7_nd168_xe_may_re_khong_xi_nhan_bi_phat_khong` | Điểm a khoản 3 Điều 7 Nghị định 168: xe máy rẽ không xi nhan bị phạt không? | `ND-168-2024::dieu_7::khoan_3::diem_a::0144` | Xe máy chuyển hướng mà không quan sát, không bảo đảm an toàn, không giảm tốc độ, không báo hướng rẽ hoặc không duy trì tín hiệu báo rẽ liên tục: phạt 600.000-800.000 đồng; trừ trường hợp đi theo hướng cong của đoạn đường không giao nhau cùng mức. |

## multi_issue_cross_article

| Review | ID | Question | Evidence Chunks | Required Facts |
| --- | --- | --- | --- | --- |
| [ ] | `rf2_draft_016_xe_may_vuot_den_do_va_khong_co_giay_phep_lai_xe_bi_xu_ly_the_nao` | Xe máy vượt đèn đỏ và không có giấy phép lái xe bị xử lý thế nào? | `ND-168-2024::dieu_7::khoan_7::diem_c::0164`<br>`ND-168-2024::dieu_18::khoan_5::diem_a::0395` | Xe máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông: phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng.<br>Người điều khiển xe mô tô hai bánh đến 125 cm3 hoặc đến 11 kW không có GPLX, dùng GPLX đã bị trừ hết điểm, GPLX không hợp lệ hoặc hết hiệu lực: phạt 2.000.000-4.000.000 đồng. |
| [ ] | `rf2_draft_017_den_do_cam_di_va_xe_may_vuot_den_do_bi_phat_the_nao` | Đèn đỏ cấm đi và xe máy vượt đèn đỏ bị phạt thế nào? | `LAW-TTATGTDB-2024::dieu_11::khoan_4::diem_c::0113`<br>`ND-168-2024::dieu_7::khoan_7::diem_c::0164` | Tín hiệu đèn màu đỏ là cấm đi.<br>Xe máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông: phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng. |
| [ ] | `rf2_draft_018_re_phai_phai_bao_tin_hieu_va_xe_may_khong_bao_re_bi_phat_the_nao` | Rẽ phải phải báo tín hiệu và xe máy không báo rẽ bị phạt thế nào? | `LAW-TTATGTDB-2024::dieu_15::khoan_2::0168`<br>`ND-168-2024::dieu_7::khoan_3::diem_a::0144` | Trước khi chuyển hướng, người điều khiển phương tiện phải quan sát, bảo đảm khoảng cách an toàn, giảm tốc độ, có tín hiệu báo hướng rẽ và dùng tín hiệu liên tục trong quá trình chuyển hướng.<br>Xe máy chuyển hướng mà không quan sát, không bảo đảm an toàn, không giảm tốc độ, không báo hướng rẽ hoặc không duy trì tín hiệu báo rẽ liên tục: phạt 600.000-800.000 đồng; trừ trường hợp đi theo hướng cong của đoạn đường không giao nhau cùng mức. |
| [ ] | `rf2_draft_019_bi_tru_het_diem_gplx_oto_thi_can_kiem_tra_va_duoc_phuc_hoi_diem_khi_nao` | Bị trừ hết điểm GPLX ô tô thì cần kiểm tra và được phục hồi điểm khi nào? | `TT-65-2024-BCA::dieu_3::0008`<br>`TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030` | Người có GPLX bị trừ hết điểm thuộc đối tượng tham gia kiểm tra kiến thức pháp luật để được phục hồi điểm GPLX.<br>Người có GPLX ô tô bị trừ hết điểm phải đạt cả nội dung lý thuyết và mô phỏng để được phục hồi điểm; nếu không đạt lý thuyết thì không được kiểm tra mô phỏng, nếu trượt mô phỏng thì được bảo lưu kết quả lý thuyết 01 năm và đăng ký kiểm tra lại sau 07 ngày làm việc. |
| [ ] | `rf2_draft_020_ban_xe_phai_thu_hoi_dang_ky_bien_so_va_bien_so_dinh_danh_duoc_quan_ly_th` | Bán xe phải thu hồi đăng ký, biển số và biển số định danh được quản lý thế nào? | `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045`<br>`LAW-TTATGTDB-2024::dieu_36::khoan_3::diem_b::0125` | Khi chuyển quyền sở hữu xe, trong 30 ngày kể từ ngày làm giấy tờ chuyển quyền sở hữu, chủ xe đứng tên trong chứng nhận đăng ký xe phải làm thủ tục thu hồi đăng ký, biển số theo quy định.<br>Khi xe hết niên hạn, hư hỏng không sử dụng được hoặc chuyển quyền sở hữu, chủ xe được giữ lại số biển số xe trong 05 năm để đăng ký cho xe khác thuộc sở hữu của mình; quá hạn thì biển số bị thu hồi vào kho biển số, trừ trường hợp biển số trúng đấu giá đi kèm xe. |

## multi_issue_same_article

| Review | ID | Question | Evidence Chunks | Required Facts |
| --- | --- | --- | --- | --- |
| [ ] | `rf2_draft_011_xe_may_khong_doi_mu_bao_hiem_va_cho_ba_nguoi_thi_bi_phat_the_nao` | Xe máy không đội mũ bảo hiểm và chở ba người thì bị phạt thế nào? | `ND-168-2024::dieu_7::khoan_2::diem_h::0142`<br>`ND-168-2024::dieu_7::khoan_3::diem_b::0145` | Người điều khiển xe máy không đội mũ bảo hiểm, đội mũ không cài quai đúng quy cách, hoặc chở người không đội/cài quai đúng quy cách: phạt 400.000-600.000 đồng; ngoại lệ khi chở người bệnh đi cấp cứu, trẻ em dưới 06 tuổi, hoặc áp giải người vi phạm pháp luật.<br>Xe máy chở từ ba người trở lên trên xe: phạt tiền từ 600.000 đồng đến 800.000 đồng. |
| [ ] | `rf2_draft_012_xe_may_vuot_den_do_va_chay_qua_toc_do_tren_20_kmh_bi_xu_ly_the_nao` | Xe máy vượt đèn đỏ và chạy quá tốc độ trên 20 km/h bị xử lý thế nào? | `ND-168-2024::dieu_7::khoan_7::diem_c::0164`<br>`ND-168-2024::dieu_7::khoan_8::diem_a::0167` | Xe máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông: phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng.<br>Xe máy chạy quá tốc độ quy định trên 20 km/h: phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng. |
| [ ] | `rf2_draft_013_oto_chuyen_lan_sai_va_dung_do_tren_phan_duong_xe_chay_bi_phat_the_nao` | Ô tô chuyển làn sai và dừng đỗ trên phần đường xe chạy bị phạt thế nào? | `ND-168-2024::dieu_6::khoan_2::diem_a::0066`<br>`ND-168-2024::dieu_6::khoan_2::diem_d::0069` | Ô tô chuyển làn không đúng nơi cho phép, không báo trước, hoặc chuyển làn không đúng quy định mỗi lần chỉ sang một làn liền kề: phạt 600.000-800.000 đồng.<br>Ô tô dừng, đỗ trên phần đường xe chạy hoặc dừng, đỗ không đúng mép đường/chiều lưu thông trong các trường hợp được liệt kê: phạt 600.000-800.000 đồng. |
| [ ] | `rf2_draft_014_oto_vuot_den_do_va_co_nong_do_con_cao_bi_phat_the_nao` | Ô tô vượt đèn đỏ và có nồng độ cồn cao bị phạt thế nào? | `ND-168-2024::dieu_6::khoan_9::diem_b::0112`<br>`ND-168-2024::dieu_6::khoan_11::diem_a::0115` | Ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông: phạt tiền từ 18.000.000 đồng đến 20.000.000 đồng.<br>Ô tô có nồng độ cồn vượt quá 80 mg/100 ml máu hoặc vượt quá 0,4 mg/l khí thở: phạt 30.000.000-40.000.000 đồng. |
| [ ] | `rf2_draft_015_xe_may_di_nguoc_chieu_va_di_vao_cao_toc_bi_phat_the_nao` | Xe máy đi ngược chiều và đi vào cao tốc bị phạt thế nào? | `ND-168-2024::dieu_7::khoan_7::diem_a::0162`<br>`ND-168-2024::dieu_7::khoan_7::diem_b::0163` | Xe máy đi ngược chiều đường một chiều, đi vào đường cấm đi ngược chiều, hoặc đi trên vỉa hè trái quy định: phạt 4.000.000-6.000.000 đồng; trừ xe ưu tiên làm nhiệm vụ khẩn cấp và trường hợp đi qua vỉa hè để vào nhà/cơ quan.<br>Xe máy đi vào đường cao tốc: phạt 4.000.000-6.000.000 đồng; trừ xe phục vụ quản lý, bảo trì đường cao tốc. |

## role_scope

| Review | ID | Question | Evidence Chunks | Required Facts |
| --- | --- | --- | --- | --- |
| [ ] | `rf2_draft_046_nguoi_ngoi_sau_xe_may_khong_doi_mu_bao_hiem_co_bi_tinh_trong_muc_phat_kh` | Người ngồi sau xe máy không đội mũ bảo hiểm có bị tính trong mức phạt không? | `ND-168-2024::dieu_7::khoan_2::diem_h::0142` | Người điều khiển xe máy không đội mũ bảo hiểm, đội mũ không cài quai đúng quy cách, hoặc chở người không đội/cài quai đúng quy cách: phạt 400.000-600.000 đồng; ngoại lệ khi chở người bệnh đi cấp cứu, trẻ em dưới 06 tuổi, hoặc áp giải người vi phạm pháp luật. |
| [ ] | `rf2_draft_047_chu_xe_o_to_khong_khai_bao_truoc_khi_cai_tao_xe_bi_phat_the_nao` | Chủ xe ô tô không khai báo trước khi cải tạo xe bị phạt thế nào? | `ND-168-2024::dieu_32::khoan_2::diem_b::0583` | Chủ xe ô tô hoặc xe tương tự không khai báo với cơ quan đăng ký xe trước khi cải tạo xe: cá nhân phạt 300.000-400.000 đồng, tổ chức phạt 600.000-800.000 đồng. |
| [ ] | `rf2_draft_048_chu_xe_khi_ban_xe_bao_lau_phai_lam_thu_tuc_thu_hoi_dang_ky_bien_so` | Chủ xe khi bán xe bao lâu phải làm thủ tục thu hồi đăng ký, biển số? | `TT-79-2024-BCA::dieu_6::khoan_5::diem_b::0045` | Khi chuyển quyền sở hữu xe, trong 30 ngày kể từ ngày làm giấy tờ chuyển quyền sở hữu, chủ xe đứng tên trong chứng nhận đăng ký xe phải làm thủ tục thu hồi đăng ký, biển số theo quy định. |
| [ ] | `rf2_draft_049_chu_xe_may_duoi_5_nam_co_phai_dua_xe_di_kiem_dinh_khi_thai_khong` | Chủ xe máy dưới 5 năm có phải đưa xe đi kiểm định khí thải không? | `TT-47-2024-BGTVT::dieu_27::khoan_1::0226` | Xe mô tô, xe gắn máy tính từ năm sản xuất đến 05 năm thì chủ xe không phải nộp hồ sơ kiểm định khí thải và không phải mang xe đến cơ sở đăng kiểm để kiểm định khí thải. |
| [ ] | `rf2_draft_050_nguoi_di_bo_duoc_qua_duong_o_dau` | Người đi bộ được qua đường ở đâu? | `LAW-TTATGTDB-2024::dieu_30::khoan_1::diem_b::0045` | Người đi bộ chỉ được qua đường ở nơi có đèn tín hiệu, vạch kẻ đường, cầu vượt hoặc hầm dành cho người đi bộ và phải tuân thủ tín hiệu; nếu không có các vị trí này thì phải quan sát, chỉ qua khi an toàn và có tín hiệu bằng tay. |

## single_issue_direct_penalty

| Review | ID | Question | Evidence Chunks | Required Facts |
| --- | --- | --- | --- | --- |
| [ ] | `rf2_draft_001_xe_may_vuot_den_do_bi_phat_bao_nhieu` | Xe máy vượt đèn đỏ bị phạt bao nhiêu? | `ND-168-2024::dieu_7::khoan_7::diem_c::0164` | Xe máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông: phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng. |
| [ ] | `rf2_draft_002_oto_vuot_den_do_bi_phat_bao_nhieu` | Ô tô vượt đèn đỏ bị phạt bao nhiêu? | `ND-168-2024::dieu_6::khoan_9::diem_b::0112` | Ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông: phạt tiền từ 18.000.000 đồng đến 20.000.000 đồng. |
| [ ] | `rf2_draft_003_xe_may_khong_doi_mu_bao_hiem_bi_phat_khong` | Xe máy không đội mũ bảo hiểm bị phạt không? | `ND-168-2024::dieu_7::khoan_2::diem_h::0142` | Người điều khiển xe máy không đội mũ bảo hiểm, đội mũ không cài quai đúng quy cách, hoặc chở người không đội/cài quai đúng quy cách: phạt 400.000-600.000 đồng; ngoại lệ khi chở người bệnh đi cấp cứu, trẻ em dưới 06 tuổi, hoặc áp giải người vi phạm pháp luật. |
| [ ] | `rf2_draft_004_xe_may_khong_co_giay_phep_lai_xe_bi_phat_bao_nhieu` | Xe máy không có giấy phép lái xe bị phạt bao nhiêu? | `ND-168-2024::dieu_18::khoan_5::diem_a::0395` | Người điều khiển xe mô tô hai bánh đến 125 cm3 hoặc đến 11 kW không có GPLX, dùng GPLX đã bị trừ hết điểm, GPLX không hợp lệ hoặc hết hiệu lực: phạt 2.000.000-4.000.000 đồng. |
| [ ] | `rf2_draft_005_oto_khong_co_giay_phep_lai_xe_bi_phat_bao_nhieu` | Ô tô không có giấy phép lái xe bị phạt bao nhiêu? | `ND-168-2024::dieu_18::khoan_8::diem_b::0407` | Người điều khiển ô tô không có GPLX, dùng GPLX đã bị trừ hết điểm, GPLX không hợp lệ hoặc hết hiệu lực: phạt 8.000.000-10.000.000 đồng. |
| [ ] | `rf2_draft_006_xe_may_chay_qua_toc_do_tren_20_kmh_bi_phat_bao_nhieu` | Xe máy chạy quá tốc độ trên 20 km/h bị phạt bao nhiêu? | `ND-168-2024::dieu_7::khoan_8::diem_a::0167` | Xe máy chạy quá tốc độ quy định trên 20 km/h: phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng. |
| [ ] | `rf2_draft_007_oto_co_nong_do_con_tren_0_4_bi_phat_bao_nhieu` | Ô tô có nồng độ cồn trên 0,4 mg/l khí thở bị phạt bao nhiêu? | `ND-168-2024::dieu_6::khoan_11::diem_a::0115` | Ô tô có nồng độ cồn vượt quá 80 mg/100 ml máu hoặc vượt quá 0,4 mg/l khí thở: phạt 30.000.000-40.000.000 đồng. |
| [ ] | `rf2_draft_008_chu_xe_khong_khai_bao_truoc_khi_cai_tao_xe_bi_phat_gi` | Chủ xe không khai báo trước khi cải tạo xe bị phạt gì? | `ND-168-2024::dieu_32::khoan_2::diem_b::0583` | Chủ xe ô tô hoặc xe tương tự không khai báo với cơ quan đăng ký xe trước khi cải tạo xe: cá nhân phạt 300.000-400.000 đồng, tổ chức phạt 600.000-800.000 đồng. |
| [ ] | `rf2_draft_009_xe_may_re_khong_bat_tin_hieu_bao_re_bi_phat_bao_nhieu` | Xe máy rẽ không bật tín hiệu báo rẽ bị phạt bao nhiêu? | `ND-168-2024::dieu_7::khoan_3::diem_a::0144` | Xe máy chuyển hướng mà không quan sát, không bảo đảm an toàn, không giảm tốc độ, không báo hướng rẽ hoặc không duy trì tín hiệu báo rẽ liên tục: phạt 600.000-800.000 đồng; trừ trường hợp đi theo hướng cong của đoạn đường không giao nhau cùng mức. |
| [ ] | `rf2_draft_010_xe_may_cho_tu_ba_nguoi_tro_len_bi_phat_bao_nhieu` | Xe máy chở từ ba người trở lên bị phạt bao nhiêu? | `ND-168-2024::dieu_7::khoan_3::diem_b::0145` | Xe máy chở từ ba người trở lên trên xe: phạt tiền từ 600.000 đồng đến 800.000 đồng. |

## validity_temporal

| Review | ID | Question | Evidence Chunks | Required Facts |
| --- | --- | --- | --- | --- |
| [ ] | `rf2_draft_036_quy_dinh_nao_cua_nd168_co_hieu_luc_tu_ngay_01_01_2026` | Quy định nào của Nghị định 168 có hiệu lực từ ngày 01/01/2026? | `ND-168-2024::dieu_53::khoan_2::0982` | Một số quy định của Nghị định 168 có hiệu lực từ ngày 01/01/2026 gồm điểm m khoản 3 Điều 6, điểm e khoản 4 Điều 26, điểm b khoản 1 Điều 27; điểm b khoản 1 Điều 32 có hiệu lực theo pháp luật về kiểm định khí thải xe mô tô, xe gắn máy. |
| [ ] | `rf2_draft_037_nghi_dinh_168_co_hieu_luc_tu_ngay_nao_theo_khoan_1_dieu_53` | Nghị định 168 có hiệu lực từ ngày nào theo khoản 1 Điều 53? | `ND-168-2024::dieu_53::khoan_1::0981` | Nghị định 168/2024/NĐ-CP có hiệu lực thi hành từ ngày 01/01/2025, trừ các quy định riêng tại khoản 2 Điều 53. |
| [ ] | `rf2_draft_038_thong_tu_47_co_hieu_luc_tu_ngay_nao` | Thông tư 47 có hiệu lực từ ngày nào? | `TT-47-2024-BGTVT::dieu_35::khoan_1::diem_a::0265` | Thông tư 47/2024/TT-BGTVT có hiệu lực từ ngày 01/01/2025 và thay thế Thông tư 16/2021/TT-BGTVT về kiểm định an toàn kỹ thuật và bảo vệ môi trường phương tiện giao thông cơ giới đường bộ. |
| [ ] | `rf2_draft_039_thong_tu_65_quy_dinh_trach_nhiem_thi_hanh_nhu_the_nao` | Thông tư 65 quy định trách nhiệm thi hành như thế nào? | `TT-65-2024-BCA::dieu_11::khoan_1::diem_a::0051` | Cục trưởng Cục Cảnh sát giao thông có trách nhiệm chỉ đạo, kiểm tra, đôn đốc việc thực hiện Thông tư 65/2024/BCA. |
| [ ] | `rf2_draft_040_bien_so_xe_theo_thong_tu_79_duoc_quy_dinh_trong_dieu_37_nhu_the_nao` | Biển số xe theo Thông tư 79 được quy định trong Điều 37 như thế nào? | `TT-79-2024-BCA::dieu_37::khoan_1::0294` | Biển số xe thực hiện theo Quy chuẩn kỹ thuật quốc gia do Bộ Công an ban hành; biển số xe đăng ký tạm thời theo phụ lục của Thông tư được in trên giấy. |
