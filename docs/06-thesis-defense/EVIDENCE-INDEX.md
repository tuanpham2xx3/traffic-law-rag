# Evidence index

| Nội dung | Artifact kiểm chứng |
| --- | --- |
| Pipeline và chất lượng OCR/corpus | `docs/03-corpus-data/corpus-v2-ocr-and-provenance-thesis-note.md` |
| Migration closeout, PDF/page audit | `docs/03-corpus-data/corpus-v2/MIGRATION-CLOSEOUT.md` |
| Audit số luật và OCR | `docs/03-corpus-data/corpus-v2/ocr-legal-number-audit-2026-09-09.md` |
| Báo cáo semantic tables | `docs/03-corpus-data/corpus-v2/table-semantic-final-report-2026-09-09.md` |
| Kế hoạch kiến trúc corpus/RAG v2 | `docs/03-corpus-data/corpus-v2/rag-v2-implementation-and-acceptance-plan.md` |
| Cơ sở nghiên cứu Legal RAG | `docs/04-research-eval/legal-rag-research-directions-evidence-plan-2026-09-16.md` |
| Thí nghiệm retrieval đời đầu | `docs/04-research-eval/corpus-v2-retrieval-ablation-thesis-note.md` |
| Gold 150 đã duyệt | `data/laws/workspace_v2/eval/gold_scale_150/human_review_20260917_complete/human_reviewed_pilot.yaml` |
| Retrieval view 138 câu answerable | `data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/gold_retrieval.yaml` |
| Tổng kết retrieval mới nhất | `data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/README.md` |
| Báo cáo structural-children cuối | `data/laws/workspace_v2/eval/gold_scale_150/retrieval_dev_138/e5_ablation_structural_children/phase3_embedding_vector_summary.md` |
| Answer/citation pilot | `data/laws/workspace_v2/eval/gold_scale_150/answer_dev_138/README.md` |
| Pilot Flash 10 câu | `data/laws/workspace_v2/eval/gold_scale_150/answer_dev_138/pilot_balanced_10_flash/rf10_1_answer_benchmark_report.json` |
| Ràng buộc VPS demo | `docs/05-phase-plans/vps-2c-2gb-40gb-demo-constraints.md` |
| Biên bản deploy FE/BE public demo và thông số nghiệm thu | `docs/07-production/public-demo-deployment-verification-2026-09-21.md` |
| Script tạo retrieval Gold view | `scripts/build_gold_scale_retrieval_view.py` |
| Script tạo answer benchmark input | `scripts/prepare_gold_scale_answer_inputs.py` |
| Script pilot qua 9Router | `scripts/run_gold_scale_answer_9router.py` |

Khi chụp số liệu vào luận văn, lưu thêm commit hash, checksum corpus/Gold, ngày chạy, GPU/CPU, model ID và command. Các file JSON chi tiết là audit trail; các file Markdown là phần diễn giải.
