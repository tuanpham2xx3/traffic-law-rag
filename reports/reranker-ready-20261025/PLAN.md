# Hoàn thiện dữ liệu reranker — điều phối nối tiếp

Nguồn gốc: 500 Silver, sau dedup/token audit còn 444. Bản gốc bất biến.

1. Xác nhận live bằng Daytona profile hiện có. Nếu không có sandbox pháp luật, lưu blocker và tiếp tục việc local; không can thiệp sandbox dự án khác. Local contract: query hiện tại + `_candidate_text` của chunk, 384 token, tokenizer v2 có hash.
2. Sinh bù 56 ô, quota topic/style giữ theo backlog; loại source bị cắt dở, TT13 ngoài đường bộ, nguồn Gold. Tối đa 3 attempt/ô; gate schema, exact quote, body visibility, dedup >=0.80 với toàn bộ câu giữ, Gold-neighbor judge và style. Nguồn/phương pháp phải giữ cùng split. Không tạo giả query chuẩn hóa.
3. Nếu đủ 500 cặp, mine 3 candidate negative/câu từ corpus train (BM25/TF-IDF local diagnostic, không gọi đó là production retrieval). Chấm label độc lập với LLM: chỉ nhận negative khi hỗ trợ 0 facts, không có giả định/nhầm phiên bản. Chỉ near similarity không đủ nhận negative. Tối thiểu 2 verified negatives/câu; không đủ thì quarantine pair.
4. Nghiệm thu schema, source hash, quote/token, dedup, provenance negative, export HTML/report/bundle draft. Chưa train. Gate cuối: đủ 500 positive +2 negative/câu và live contract verified mới PASS train-ready; nếu không thì STOP_NOT_MET, số thực đạt và blocker rõ ràng.

Budget 3 vòng refill + tối đa 180 request model cho refill/negative stage; provider 3 lỗi liên tiếp thì dừng. Không giảm gate để đủ số, không xóa dữ liệu cũ, không đổi production. Chưa bao gồm tạo bộ validation/test độc lập mới; thiếu bộ đó cũng khóa train.

Nhánh hoàn thiện sau 482: người dùng tiếp tục yêu cầu sinh đủ. 18 ô thiếu được phép đổi nghiệp vụ sang nguồn đường bộ chưa dùng, giữ style, source split/caps và toàn bộ quality gate. Ghi mọi thay đổi quota trong quota-reallocation.json. Tối đa 2 lượt bổ sung, tổng request vẫn trong budget. Không giữ quota hẹp bằng biến thể lặp. Đây là 500 positive candidates, chưa gọi là train-ready.

Checkpoint live 2026-10-25: `daytona list -f json` chỉ trả b9b9c3ed (corpus_law_vps, trống) và 07678e1b (2048pvp); read-only exec xác nhận không có /home/daytona/traffic-rag. Profile local chỉ có initial. https://apipl.tuanpq.com/health trả 404. Tiếp tục local, giữ live_contract_verified=false.
