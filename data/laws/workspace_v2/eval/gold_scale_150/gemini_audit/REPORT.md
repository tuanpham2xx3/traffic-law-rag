# Gemini Gold v2 audit

- Model: `ag/gemini-3.1-pro-low`
- Gold cases: **210**
- Corpus chunks: **5088**
- Verdicts: `{'needs_fix': 22, 'pass': 185, 'insufficient_evidence': 3}`
- Severities: `{'medium': 4, 'none': 185, 'high': 17, 'low': 2, 'critical': 2}`
- Token usage: **950,958**
- Source Gold and corpus were not modified.

## Cases requiring attention

### synthetic_71bf010b4c99 — needs_fix / critical

- Types: `incorrect_answer, outdated_legal_provision`
- Supported docs: `TT-65-2024-BCA, TT-13-2025-BCA-P1`
- Analysis: Đáp án (gold) đang sử dụng nội dung nguyên thủy của điểm a khoản 1 Điều 6 Thông tư 65/2024/TT-BCA quy định nội dung kiểm tra theo quy định của Bộ trưởng Bộ GTVT. Tuy nhiên, bằng chứng cung cấp văn bản TT-13-2025-BCA-P1 (Điều 6) đã sửa đổi trực tiếp điều khoản này, quy định nội dung kiểm tra lý thuyết được thực hiện theo bộ câu hỏi do Cục Cảnh sát giao thông xây dựng và ban hành. Việc dùng luật đã bị sửa đổi dẫn đến sai lệch bản chất pháp lý.
- Suggested action: Cập nhật expected_answer và required_facts theo nội dung đã được sửa đổi tại Thông tư 13/2025/TT-BCA, trong đó cơ quan ban hành bộ câu hỏi là Cục Cảnh sát giao thông. Cần bổ sung TT-13-2025-BCA-P1 vào expected_doc_ids.

### synthetic_ff8df6fb94d9 — needs_fix / critical

- Types: `contradicts_evidence, missing_crucial_variable, wrong_citation_mapping`
- Supported docs: `ND-168-2024`
- Analysis: Gold chứa 2 lỗi nghiêm trọng. Thứ nhất, Expected answer khẳng định 'Tài liệu không đề cập mức phạt nếu nồng độ cồn vượt quá ngưỡng 80mg...' là hoàn toàn sai, vì evidence có chunk 0265 (phạt 18-20 triệu) và 0297 (phạt 400-600k) cho ngưỡng này. Thứ hai, câu hỏi thiếu biến số bắt buộc là 'loại phương tiện' (ví dụ Điều 8 và Điều 9 có các mức phạt hoàn toàn khác nhau cho cùng một ngưỡng nồng độ cồn) nhưng answer không yêu cầu làm rõ điều này. Ngoài ra, supported_by bị gộp chung sai.
- Suggested action: Bắt buộc bổ sung loại phương tiện vào câu hỏi (ví dụ: 'Người điều khiển xe ô tô/xe máy...'). Cập nhật lại toàn bộ expected_answer và required_facts để phản ánh đúng mức phạt cho cả 3 ngưỡng nồng độ cồn dựa trên phương tiện tương ứng. Phân tách đúng chunk_id cho từng fact.

### synthetic_01c1e48c4bfd — insufficient_evidence / high

- Types: `missing_evidence`
- Supported docs: ``
- Analysis: Evidence được cung cấp chỉ chứa các điểm từ a đến h của khoản 3 Điều 12 (tương ứng với 8 trường hợp), bị thiếu các điểm từ i đến n. Do đó không đủ dữ kiện để đối chiếu 13 trường hợp nêu trong expected_answer và required_facts.
- Suggested action: Bổ sung các chunk chứa các điểm i, k, l, m, n của khoản 3 Điều 12 Luật Trật tự, an toàn giao thông đường bộ vào evidence, hoặc điều chỉnh câu hỏi và đáp án chỉ hỏi về các trường hợp có trong evidence.

### synthetic_04a784163e61 — needs_fix / high

- Types: `missing_condition, incorrect_answer`
- Supported docs: `ND-168-2024`
- Analysis: Câu hỏi thiếu thông tin về loại phương tiện (ô tô, xe máy...). Đáp án nhận diện được việc thiếu thông tin về 'xe ưu tiên' nhưng lại vi phạm nguyên tắc khi tự mặc định mức phạt là 400.000 - 600.000 đồng (theo Điều 6) nếu không phải xe ưu tiên. Evidence cho thấy cùng hành vi này ở Điều 7 có mức phạt khác (200.000 - 400.000 đồng). Câu hỏi mập mờ dữ kiện đối tượng thì không được tự chọn một trường hợp mặc định để đưa ra mức phạt.
- Suggested action: Sửa câu hỏi để xác định rõ loại phương tiện (ví dụ: 'Người điều khiển xe ô tô...'). Hoặc sửa đáp án thành 'Không thể trả lời chính xác vì chưa rõ loại phương tiện (mức phạt khác nhau tùy loại xe) và chưa rõ có phải xe ưu tiên đang làm nhiệm vụ hay không.'

### synthetic_394dbc35fdf6 — needs_fix / high

- Types: `missing_amendment_citation, superseded_provision`
- Supported docs: `ND-168-2024, ND-238-2026`
- Analysis: Câu trả lời và trích dẫn hiện tại chỉ dựa trên văn bản gốc (Nghị định 168/2024). Trong evidence có cung cấp Nghị định 238/2026 sửa đổi trực tiếp điểm b khoản 3 Điều 21. Mặc dù mức phạt đối với 'xe ô tô đầu kéo' không thay đổi, hệ thống RAG cần phải trích dẫn văn bản sửa đổi bổ sung có hiệu lực mới nhất để đảm bảo tính chính xác về mặt pháp lý.
- Suggested action: Bổ sung 'ND-238-2026' vào expected_doc_ids. Bổ sung chunk 'ND-238-2026::dieu_8::khoan_2::0022' vào required_facts và expected_citations. Cập nhật expected_answer để phản ánh nội dung văn bản sửa đổi nếu cần.

### synthetic_3d9c09b6d888 — needs_fix / high

- Types: `missing_condition, incomplete_answer`
- Supported docs: `ND-165-2024`
- Analysis: Câu hỏi hỏi chung về việc 'không thỏa thuận được về việc mở rộng đường cao tốc' nhưng pháp luật có nhiều mức xử lý tùy theo giai đoạn: nếu thỏa thuận không thành công theo Điều 46 thì chuyển sang Điều 47, không thành công theo Điều 47 thì chuyển sang Điều 48. Đáp án tự chọn trường hợp mặc định tại Điều 49 (chấm dứt hợp đồng, vốn chỉ áp dụng khi không thỏa thuận được theo khoản 2 hoặc khoản 3 Điều 48 Luật Đường bộ) là vi phạm nguyên tắc không tự chọn trường hợp mặc định khi câu hỏi thiếu dữ kiện, làm thay đổi hoàn toàn kết luận. Ngoài ra, đáp án cũng thiếu yêu cầu 'thực hiện theo quy định của Nghị định số 35/2021/NĐ-CP' được quy định tại Điều 49.
- Suggested action: Bổ sung vào câu hỏi điều kiện cụ thể (ví dụ: 'không thỏa thuận được theo quy định tại khoản 2 hoặc khoản 3 Điều 48 Luật Đường bộ'). Đồng thời bổ sung cụm 'thực hiện theo quy định của Nghị định số 35/2021/NĐ-CP' vào expected_answer và required_facts.

### synthetic_3dbf47958787 — needs_fix / high

- Types: `missing_information`
- Supported docs: `LAW-DUONGBO-2024`
- Analysis: Câu hỏi yêu cầu nêu trách nhiệm của người quản lý, sử dụng đường cao tốc khi phát hiện nguy cơ xảy ra sự cố. Theo khoản 3 Điều 51, trách nhiệm này bao gồm toàn bộ các điểm a, b, c và d (dừng sử dụng đường cao tốc, thực hiện biện pháp an toàn, bảo vệ hiện trường, thông báo cho cơ quan chức năng). Đáp án hiện tại chỉ nêu điểm b là thiếu nghiêm trọng các trách nhiệm bắt buộc khác.
- Suggested action: Bổ sung đầy đủ các trách nhiệm theo điểm a, c, d khoản 3 Điều 51 Luật Đường bộ vào expected_answer và required_facts. Cập nhật expected_citations_v1 tương ứng.

### synthetic_53127abed11c — insufficient_evidence / high

- Types: `missing_evidence`
- Supported docs: `LAW-TTATGTDB-2024-P1`
- Analysis: Câu hỏi và đáp án mong đợi yêu cầu liệt kê đủ 13 tình huống (tương ứng điểm a đến n khoản 3 Điều 12). Tuy nhiên evidence cung cấp chỉ có thông tin đến điểm h, thiếu mất các tình huống từ điểm i đến điểm n.
- Suggested action: Bổ sung đầy đủ các chunk chứa nội dung từ điểm i đến điểm n của khoản 3 Điều 12 Luật Trật tự, an toàn giao thông đường bộ.

### synthetic_7597e95258ad — needs_fix / high

- Types: `missing_info, incorrect_claim`
- Supported docs: `ND-168-2024`
- Analysis: Câu trả lời dự kiến khẳng định mức phạt được chia làm 2 trường hợp (trên 100% đến 150% và trên 150%) là sai. Theo các bằng chứng được cung cấp, hành vi này có tới 5 mức phạt tùy thuộc vào tỷ lệ vượt: 10%-30%, 30%-50%, 50%-100%, 100%-150% và trên 150%. Việc thiếu sót các trường hợp này làm thay đổi bản chất của câu trả lời.
- Suggested action: Bổ sung đầy đủ các mức phạt tương ứng với từng tỷ lệ vượt (từ trên 10% đến trên 150%) vào câu trả lời, hoặc sửa câu hỏi để chỉ định cụ thể một mức tỷ lệ vượt khối lượng.

### synthetic_77f86ecaf968 — needs_fix / high

- Types: `missing_information, contradicts_evidence`
- Supported docs: `ND-168-2024`
- Analysis: Câu trả lời kết luận sai khi cho rằng 'Gói tài liệu không cung cấp mức phạt nếu tỷ lệ vượt trọng tải nằm ngoài các khoảng này'. Trong khi đó, evidence cung cấp đầy đủ các mức phạt cho các tỷ lệ vượt trọng tải khác bao gồm: 30%-50% (phạt 3-5 triệu, chunk 0517), 50%-100% (phạt 5-7 triệu, chunk 0521), 100%-150% (phạt 7-8 triệu, chunk 0526) và trên 150% (phạt 8-12 triệu, chunk 0528). Việc bỏ sót các thông tin này làm sai lệch nghiêm trọng tính đầy đủ của câu trả lời.
- Suggested action: Xóa câu khẳng định tài liệu không cung cấp các mức phạt khác. Bổ sung đầy đủ các trường hợp tỷ lệ vượt trọng tải (30-50%, 50-100%, 100-150%, trên 150%) và mức phạt tương ứng vào expected_answer và required_facts dựa trên các chunk 0517, 0521, 0526, 0528.

### synthetic_78292ee1a091 — needs_fix / high

- Types: `missing_exception`
- Supported docs: `TT-47-2024-BGTVT`
- Analysis: Câu trả lời và required_facts thiếu ngoại lệ quan trọng về thời hạn 05 ngày làm việc: '(trừ các trường hợp quy định khoản 5 Điều 20 Thông tư này)' theo như ghi nhận tại khoản 2 Điều 23.
- Suggested action: Bổ sung ngoại lệ '(trừ các trường hợp quy định khoản 5 Điều 20 Thông tư này)' vào quy định về thời hạn kiểm tra, đánh giá hồ sơ thiết kế trong expected_answer và required_facts.

### synthetic_7d44ec4f341f — needs_fix / high

- Types: `missing_information`
- Supported docs: `LAW-TTATGTDB-2024-P1`
- Analysis: Câu hỏi yêu cầu liệt kê các nội dung hợp tác quốc tế nhưng expected_answer và required_facts đã bỏ sót điểm đ (giải quyết tai nạn giao thông đường bộ) và điểm e (thực hiện nội dung hợp tác quốc tế khác) của khoản 2 Điều 8 được cung cấp trong evidence. Với câu hỏi yêu cầu liệt kê toàn bộ danh sách, đáp án bắt buộc phải bao phủ đầy đủ các điểm có trong văn bản được cung cấp.
- Suggested action: Bổ sung nội dung tại điểm đ và điểm e khoản 2 Điều 8 Luật Trật tự, an toàn giao thông đường bộ vào expected_answer và required_facts.

### synthetic_82b3705fb08a — needs_fix / high

- Types: `incorrect_structure`
- Supported docs: `ND-238-2026`
- Analysis: Câu hỏi và đáp án hiểu sai cấu trúc văn bản. Theo evidence (chunk 0029), điểm b khoản 1 Điều 9 quy định 'Bổ sung điểm k, điểm l vào sau điểm i...'. Do đó, cả điểm k và điểm l mới đều được bổ sung bởi cùng một điểm b của khoản 1 Điều 9. Câu hỏi tách ra 'bổ sung tại điểm b và điểm l' và đáp án ghi 'Tại điểm b (bổ sung điểm k)' và 'Tại điểm l (sửa đổi, bổ sung)' là sai cấu trúc pháp lý (nhầm lẫn điểm l được bổ sung với một điểm độc lập của khoản 1).
- Suggested action: Sửa câu hỏi thành hỏi về các hành vi vi phạm được bổ sung tại điểm b khoản 1 Điều 9 (tức là bao gồm cả điểm k và điểm l). Cập nhật lại expected_answer và required_facts cho đúng cấu trúc.

### synthetic_8b5d4f593413 — needs_fix / high

- Types: `incorrect_answer, missing_information`
- Supported docs: `ND-241-2026`
- Analysis: Câu trả lời đã làm sai lệch điều kiện pháp lý của tuyến đường: văn bản gốc quy định tuyến đường 'có lưu lượng tham gia giao thông cao và không bảo đảm trật tự, an toàn giao thông' (đặc điểm đường), nhưng câu trả lời lại viết 'có lưu lượng tham gia giao thông cao nhằm bảo đảm trật tự an toàn giao thông' (mục đích). Hơn nữa, câu trả lời bị thiếu phần 'đáp ứng nhu cầu phát triển kinh tế - xã hội, bảo đảm quốc phòng, an ninh trên địa bàn' so với nội dung sửa đổi tại evidence.
- Suggested action: Sửa lại expected_answer và required_facts bám sát nguyên văn điểm c khoản 2 Điều 13, giữ nguyên cụm 'không bảo đảm trật tự, an toàn giao thông' như một điều kiện của tuyến đường và bổ sung các mục đích bị thiếu.

### synthetic_ab9c9a704f71 — needs_fix / high

- Types: `missing_information`
- Supported docs: `ND-238-2026`
- Analysis: Câu trả lời dự kiến bị thiếu hành vi vi phạm tại điểm b của khoản 3a mới được bổ sung. Khoản 3a quy định phạt tiền đối với 'một trong các hành vi sau đây', gồm điểm a (vượt quá khối lượng) và điểm b (kéo theo xe không đúng đối tượng được cứu hộ). Câu trả lời hiện tại chỉ nêu điểm a.
- Suggested action: Bổ sung hành vi vi phạm tại điểm b khoản 3a Điều 10 (Điều khiển xe ô tô cứu hộ giao thông đường bộ kéo theo xe không đúng đối tượng được cứu hộ) vào expected_answer và required_facts.

### synthetic_b94941758f44 — insufficient_evidence / high

- Types: `missing_evidence`
- Supported docs: `LAW-TTATGTDB-2024-P1`
- Analysis: Câu hỏi yêu cầu liệt kê 'tất cả' các tình huống theo khoản 3 Điều 12 (bao gồm từ điểm a đến điểm n), nhưng evidence được cung cấp chỉ chứa các điểm từ a đến h, thiếu hoàn toàn các điểm i, k, l, m, n. Do đó, evidence không đủ để trả lời trọn vẹn câu hỏi.
- Suggested action: Bổ sung các chunk tương ứng với điểm i, k, l, m, n của khoản 3 Điều 12 vào danh sách evidence.

### synthetic_be0b256d8089 — needs_fix / high

- Types: `incorrect_factual_claim, missing_required_info`
- Supported docs: `ND-238-2026`
- Analysis: Câu trả lời dự kiến khẳng định 'Nếu là Trưởng Công an cấp xã: ... không quy định quyền phạt tiền hay tước giấy phép trong đoạn trích này' là sai thực tế. Căn cứ vào chunk ND-238-2026::dieu_14::khoan_4::diem_c::0075, Trưởng Công an cấp xã có quyền 'Tước quyền sử dụng giấy phép, chứng chỉ hành nghề có thời hạn...'. Do đó, expected_answer và required_facts đã bỏ sót thông tin và đưa ra kết luận sai lệch so với evidence.
- Suggested action: Sửa lại expected_answer và required_facts để ghi nhận rằng Trưởng Công an cấp xã có quyền tước quyền sử dụng giấy phép (theo điểm c khoản 4 Điều 14). Bổ sung chunk 0075 vào danh sách trích dẫn.

### synthetic_ce3125f4759c — needs_fix / high

- Types: `missing_information, incorrect_fact`
- Supported docs: `ND-241-2026`
- Analysis: Câu trả lời và required_facts chỉ liệt kê 6 cấu thành (từ điểm a đến điểm e). Tuy nhiên, theo đoạn trích (evidence), khoản 2 Điều 24 Nghị định 241/2026/NĐ-CP (hoặc văn bản tương ứng) còn quy định thêm điểm g (Trung tâm quản lý hệ thống giao thông thông minh) và điểm l (Hệ thống quản lý, bảo trì thông minh kết cấu hạ tầng giao thông đường bộ). Việc thiếu các cấu thành này làm đáp án không đầy đủ đối với một câu hỏi yêu cầu liệt kê.
- Suggested action: Bổ sung nội dung của điểm g và điểm l vào expected_answer và required_facts. Gỡ bỏ con số '6' ở đầu câu trả lời hoặc sửa lại cho chính xác tổng số cấu thành.

### synthetic_f1c29b7eb8c9 — needs_fix / high

- Types: `missing_information`
- Supported docs: `LAW-DUONGBO-2024`
- Analysis: Câu hỏi yêu cầu liệt kê các phương thức tính cước đối với xe taxi, nhưng expected_answer và required_facts bị thiếu phương thức 'Tiền cước theo thoả thuận với đơn vị kinh doanh vận tải' được quy định tại điểm c khoản 9 Điều 56 Luật Đường bộ 2024. Với câu hỏi yêu cầu liệt kê đầy đủ, việc thiếu trường hợp này làm sai lệch đáp án.
- Suggested action: Bổ sung phương thức 'Tiền cước theo thoả thuận với đơn vị kinh doanh vận tải' vào câu trả lời, required_facts và thêm chunk LAW-DUONGBO-2024::dieu_56::khoan_9::diem_c::0550 vào expected_citations.

### synthetic_3ba0355321ad — needs_fix / low

- Types: `unsupported_claim`
- Supported docs: `TT-13-2025-BCA-P1`
- Analysis: Expected_answer có đưa thêm cụm thông tin '(sửa đổi Điều 4 Thông tư 34/2018/TT-BCA)' vốn không hề xuất hiện trong bất kỳ chunk evidence nào được cung cấp. Vi phạm nguyên tắc chỉ sử dụng evidence.
- Suggested action: Xóa cụm '(sửa đổi Điều 4 Thông tư 34/2018/TT-BCA)' khỏi expected_answer.

### synthetic_4b38d7838a77 — needs_fix / low

- Types: `imprecise_citations`
- Supported docs: `LAW-TTATGTDB-2024-P2`
- Analysis: Nội dung expected_answer và required_facts trả lời đúng và đủ theo văn bản. Tuy nhiên, trường 'supported_by' của mỗi required_fact đang liệt kê toàn bộ 8 chunk (từ điểm a đến điểm h), trong khi mỗi fact chỉ thuộc về một chunk cụ thể (ví dụ: kiểm tra nồng độ cồn chỉ thuộc điểm a).
- Suggested action: Sửa lại trường supported_by của từng required_fact để map chính xác với duy nhất 1 chunk_id tương ứng.

### synthetic_00a3715894c2 — needs_fix / medium

- Types: `missing_condition, imprecise_citations`
- Supported docs: `LAW-TTATGTDB-2024-P2`
- Analysis: Trường hợp 3 trong expected_answer và required_fact 3 thiếu điều kiện '(không kể chỗ của người lái xe)' khi nhắc đến 'xe ô tô chở người đến 08 chỗ', đây là chi tiết quan trọng làm thay đổi phạm vi xe được áp dụng theo điểm c khoản 3. Ngoài ra, trường 'supported_by' của mỗi required_fact đang liệt kê cả 3 chunk thay vì map 1-1 với chunk cụ thể tương ứng.
- Suggested action: Thêm cụm '(không kể chỗ của người lái xe)' vào required_fact 3 và expected_answer. Cập nhật lại supported_by của từng required_fact để trỏ đúng vào 1 chunk tương ứng (fact 1 trỏ vào điểm a, fact 2 vào điểm b, fact 3 vào điểm c).

### synthetic_100b057b9855 — needs_fix / medium

- Types: `incomplete_answer`
- Supported docs: `ND-168-2024`
- Analysis: Câu trả lời đã nêu đúng mức phạt tiền từ 4.000.000 đến 6.000.000 đồng đối với cá nhân. Tuy nhiên, theo điểm h khoản 19 Điều 32 (chunk 0734), hành vi này còn bị áp dụng biện pháp khắc phục hậu quả là buộc tháo dỡ thiết bị âm thanh, ánh sáng lắp đặt trên xe. Việc thiếu thông tin về biện pháp khắc phục hậu quả làm câu trả lời pháp lý chưa đầy đủ toàn diện.
- Suggested action: Bổ sung thêm thông tin về biện pháp khắc phục hậu quả: ngoài phạt tiền, cá nhân vi phạm còn bị buộc tháo dỡ thiết bị âm thanh, ánh sáng lắp đặt trên xe theo điểm h khoản 19 Điều 32.

### synthetic_666e17ae9d31 — needs_fix / medium

- Types: `wrong_citation_mapping`
- Supported docs: `ND-168-2024`
- Analysis: Nội dung câu trả lời và expected_answer hoàn toàn chính xác so với evidence khi chỉ ra sự thiếu hụt dữ kiện về loại cơ sở. Tuy nhiên, mapping trong required_facts bị sai: Fact 1 (Cơ sở thử nghiệm) và Fact 2 (Cơ sở đăng kiểm) đều đang gộp chung cả hai chunk 0867 và 0872. Cần phải trích dẫn độc lập.
- Suggested action: Sửa lại danh sách supported_by của từng required_facts: Fact 1 về cơ sở thử nghiệm chỉ trích dẫn 0867; Fact 2 về cơ sở đăng kiểm chỉ trích dẫn 0872.

### synthetic_a9d0aeaba09b — needs_fix / medium

- Types: `wrong_citation_mapping, incomplete_list_in_answer`
- Supported docs: `ND-168-2024`
- Analysis: Expected answer kết luận đúng là thiếu thông tin để trả lời, nhưng lại tự ý chọn lọc chỉ 3 hành vi vi phạm để làm ví dụ, bỏ qua rất nhiều hành vi khác có trong evidence (như học viên không đeo phù hiệu 0806, chạy sai tuyến 0808, chở người sai quy định 0807, quá số lượng học viên 0828). Bên cạnh đó, các required_facts đang gộp chung tất cả chunk_ids (0811, 0812, 0815) cho mọi fact là sai lệch về trích dẫn (ví dụ: lỗi của giáo viên không thể map với chunk 0812, 0815 của cơ sở đào tạo).
- Suggested action: Sửa lại câu hỏi để chỉ định rõ một hành vi vi phạm cụ thể (vd: 'Giáo viên dạy thực hành không mang giấy phép xe tập lái bị phạt bao nhiêu?'). Nếu giữ nguyên câu hỏi chung chung, expected answer phải liệt kê toàn bộ các hành vi trong evidence. Tách riêng supported_by cho từng required_fact (Fact 1 chỉ map 0811, Fact 2 chỉ map 0812, v.v.).

