# Reranker v2: A/B offline và kiểm tra live

Ngày chạy: 2026-10-03  
Corpus: `corpus-v2-20260926-validity-v10-new`  
Gold: 87 câu trả lời được trong Gold v2 đã duyệt  
Model: `legal-reranker-v2-int8`, ONNX INT8, CPU 2 luồng  
Luồng ứng viên: BM25 safe router Top-50 → cross-encoder → Top-20

## Kết quả A/B

| Chỉ số theo vị trí pháp lý ổn định | Không neural reranker | ONNX reranker | Chênh lệch |
| --- | ---: | ---: | ---: |
| MRR@10 | 0,753 | 0,872 | +0,119 |
| Recall@10 | 0,885 | 0,952 | +0,067 |
| nDCG@10 | 0,754 | 0,867 | +0,113 |
| All-hit@10 | 0,828 | 0,920 | +0,092 |
| Recall@20 | 0,927 | 0,964 | +0,036 |
| Retrieval P50 | 0,150 giây | 1,498 giây | +1,348 giây |
| Retrieval P95 | 0,265 giây | 2,165 giây | +1,900 giây |

Reranker áp dụng thành công 87/87 câu, không có fallback. Chỉ số exact
chunk ID thấp do Gold còn ordinal chunk của build cũ; quyết định promotion
dùng định danh pháp lý ổn định `văn bản/điều/khoản/điểm`.

## Kiểm tra end-to-end sau promotion có bảo vệ

- Feature flag: `TRAFFIC_RAG_RERANKER_ENABLED=true`.
- Candidate pool: 50; batch 4; CPU threads 2.
- Latency budget: 5 giây; lỗi/model chậm tự fallback về BM25.
- Health/ready: pass, worker 2/2.
- Gold pinned live: 15/15 terminal; fact recall 1,00; citation recall và
  precision 1,00; refusal 3/3; P50 5,696 giây; P95 16,476 giây.
- Functional chính (trả lời, citation, feedback, XSS, responsive): pass.
- Test khôi phục hội thoại sau reload: fail lặp lại vì chỉ khôi phục user
  message, chưa thấy assistant message. Root cause là BE chỉ ghi lịch sử
  assistant khi `result.ok=true`, trong khi FE vẫn hiển thị thông điệp từ chối
  nằm ở `outcome.user_message`/`error.user_message`.

## Hotfix lịch sử và lựa chọn số thread

- Release `rag-v66-terminal-history` lưu cả terminal assistant ở trạng thái
  `refused`/`failed`; reload Playwright pass 1/1 và functional live pass 2/2.
- Backend regression: 73/73 test worker, history và API pass.
- Reranker P95: 2 thread 2,009 giây; 3 thread 1,820 giây; 4 thread 1,563 giây.
- Load live 1/2/5 user đều pass ở cả 2 và 4 thread. Với 4 thread, median toàn
  request giảm 6,027 → 5,636 giây; max giảm 17,415 → 13,257 giây; recovery
  giảm 4,749 → 4,578 giây.
- Daytona bị cgroup giới hạn đúng 4 CPU (`cpu.max=400000/100000`). Kết quả tải
  thực tế cho thấy 4 thread không gây regression, nên production chốt 4 thread.

## Quyết định

Giữ reranker ONNX dưới feature flag và fallback. Model đạt toàn bộ gate về
MRR, recall, all-hit và không fallback; chi phí latency phù hợp demo. Không
dùng exact chunk ordinal làm metric chính cho các lần rebuild corpus sau.

Artifact chi tiết:

- `data/laws/eval/research/reranker_ab_v2/result.json`
- `data/laws/eval/research/reranker_ab_v2/result-t3.json`
- `data/laws/eval/research/reranker_ab_v2/result-t4.json`
- `data/laws/eval/live_playwright_gold/20261003-v65-reranker50-canary/`
- `data/laws/eval/live_playwright_gold/20261003-v65-reranker50-functional/`
- `data/laws/eval/live_playwright_gold/20261003-v66-functional-final/`
- `data/laws/eval/live_playwright_gold/20261003-v66-load-reranker-t2/`
- `data/laws/eval/live_playwright_gold/20261003-v66-load-reranker-t4/`
