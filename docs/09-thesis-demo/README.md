# Traffic-RAG v2 — Demo & Thesis Workspace

Khu vực tổng hợp sạch cho demo và báo cáo đồ án. Artifact lớn vẫn được tham chiếu
bằng đường dẫn ổn định trong repo gốc; không copy cache, secret hoặc runtime database.

## Trạng thái nghiệm thu

- FE: `https://pl.tuanpq.com`
- BE: `https://apipl.tuanpq.com`
- Runtime: Daytona `rag-v65-scope-routing`
- Gold live pinned: 15/15, fact/citation recall và precision đều 1.0
- Refusal holdout: 35/35 sau taxonomy adjudication
- Security live: pass, verification failures 0
- Functional live: 2/2 pass
- Load: concurrency 1/5 pass; concurrency 10 có 6 accepted + 4 controlled 429, không có request failure
- Gold expanded live: 90/90 terminal; fact recall 0.6025 và citation recall 0.1724, cần review chất lượng nội dung trước nghiệm thu cuối

## Artifact chính

- Gold expanded 90 câu: `data/laws/eval/gold-expanded-approved-v1/cases.json`
- Gold live: `data/laws/eval/live_playwright_gold/20261003-v65-live/gold-summary.json`
- Refusal holdout: `data/laws/eval/refusal-taxonomy-v2/live-v65-holdout-20261003/summary-adjudicated.json`
- Security: `data/laws/eval/security-v65-20261003/security-results.json`
- Load 1/5/10: `data/laws/eval/live-load-v65-20261003/`
- Functional: `frontend/.tmp/playwright-functional-v65-20261003/`

## Baseline retrieval cho báo cáo

- `data/laws/eval/research/gold_v2_approved_phase4_e5/phase4_retrieval_report.json`
- C3 shortlist: `data/laws/eval/research/c3_retrieval_improvement/c3_candidate_gate_eval.json`
- Đây là baseline offline; chưa dùng để tuyên bố Recall@20 live.

## Việc còn lại

Xem [plan-status-2026-10-03.md](../06-campaigns/plan-status-2026-10-03.md). Còn lại:
Gold mở rộng live 90 câu, retrieval R@20/MRR/nDCG trên corpus hiện hành, citation/PDF
audit toàn diện và hoàn thiện báo cáo thesis.

## Quy tắc workspace sạch

1. Chỉ copy source cần chạy demo, manifest corpus, config mẫu và docs báo cáo.
2. Không copy `.tmp`, cache, secrets hoặc database runtime.
3. Mọi metric phải kèm artifact, commit/release ID và ngày chạy.
4. Không gọi kết quả 15 câu là chất lượng toàn corpus.
