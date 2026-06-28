# Traffic-RAG - Báo cáo tổng kết và đánh giá Phase 4

Báo cáo này chốt trạng thái sau đợt triển khai E5-base, validity metadata, reranker nhẹ và graph-guided retrieval thử nghiệm. Ngày tổng kết: 2026-06-04.

---

## 1. Kết luận nhanh

| Hạng mục | Kết luận |
|---|---|
| Default retriever hiện tại | Giữ `bm25_safe_router` |
| Dense E5-only | Không đủ tốt để làm default |
| Hybrid BM25 + E5 RRF | Hòa baseline, chưa đáng đổi default |
| Phase 4 reranker/graph | Đã có candidate vượt gate trên 40 case |
| Candidate metric tốt nhất | `graph_bm25_e5_safe_full_top20` |
| Candidate chi phí thấp nên theo dõi | `rerank_bm25_safe_top50` |
| Gold set mở rộng | Chưa triển khai; để người dùng nghiên cứu sau cùng |

Quyết định hiện tại: chưa đổi pipeline mặc định. `bm25_safe_router` tiếp tục là baseline/default; Phase 4 được giữ như nhánh research candidate đã có test và report.

---

## 2. Phạm vi đã triển khai

| Nhóm việc | Artifact |
|---|---|
| E5-base chạy trực tiếp trong repo | `embedding/`, `traffic_eval/retrieval/embedding_vector_ablation.py` |
| E5 vector cache local | `data/laws/vectors/e5_base/` |
| E5 benchmark report | `data/laws/eval/research/e5_base_demo/` |
| Validity metadata tối thiểu | `data/laws/metadata/validity_overrides.yaml` |
| Helper load/merge metadata | `research/validity_metadata.py` |
| Phase 4 reranker/graph retrieval | `research/phase4_retrieval.py` |
| Phase 4 benchmark report | `data/laws/eval/research/phase4_reranker_demo/` |
| Unit tests mới | `tests/test_validity_metadata.py`, `tests/test_phase4_retrieval.py` |
| Báo cáo research chi tiết | `docs/04-research-eval/traffic-rag-research-tong-ket-danh-gia-dinh-huong-e5-base-phase-4.md` |

---

## 3. Kết quả kiểm thử

Lệnh đã chạy:

```powershell
py -3 -m pytest -q
py -3 -m tools.docs.build_docs_html
```

Kết quả:

| Gate | Trạng thái |
|---|---|
| Full test suite | Pass, `57 passed` |
| Build docs HTML | Pass |
| Phase 4 benchmark report | Đã sinh JSON/MD/CSV |
| Empty result rate | `0.000` ở các variant chính |

---

## 4. Kết quả E5-base

E5-base đã chạy được trong repo, có cache và server demo, nhưng chưa đủ để thay baseline.

| Variant | Nhận xét |
|---|---|
| Dense E5-only | Thua `bm25_safe_router` ở exact chunk retrieval |
| Dense E5 có filter | Tốt hơn dense full-corpus nhưng vẫn chưa qua gate |
| Hybrid BM25 + E5 | Gần hoặc ngang baseline, latency cao hơn |

Đánh giá: E5-base có giá trị làm nguồn candidate phụ và demo neural retrieval, không nên làm retriever chính ở thời điểm này.

---

## 5. Kết quả Phase 4

Benchmark Phase 4 chạy trên 40 case hiện tại với `top_k=10`, `candidate_k=50`, `graph_seed_k=20`, có bật optional E5 local cache.

| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.900 | 0.775 | 0.825 | 0.950 | 0.673 | 0.000 | 12.855 | 41.824 |
| `rerank_bm25_safe_top50` | 0.925 | 0.800 | 0.850 | 0.950 | 0.678 | 0.000 | 44.880 | 100.074 |
| `graph_bm25_e5_safe_full_top20` | 0.950 | 0.825 | 0.875 | 0.950 | 0.684 | 0.000 | 138.638 | 208.368 |

Gate Phase 4: pass.

Đánh giá:

- `rerank_bm25_safe_top50` là candidate thực dụng nhất để tiếp tục kiểm chứng vì tăng metric so với baseline và latency còn thấp.
- `graph_bm25_e5_safe_full_top20` là candidate tốt nhất theo metric, nhưng phụ thuộc E5 cache và có latency cao hơn.
- Graph không kèm E5 chưa cải thiện baseline rõ ràng, nên không nên tách graph thành default riêng.
- Các fail còn lại chủ yếu vẫn nằm ở câu hỏi multi-hop hoặc validity/action cần đủ nhiều căn cứ.

---

## 6. Quyết định kỹ thuật

| Quyết định | Trạng thái |
|---|---|
| Đổi default sang dense E5 | Không |
| Đổi default sang hybrid E5 | Không |
| Đổi default sang Phase 4 ngay | Chưa |
| Giữ Phase 4 làm candidate | Có |
| Giữ gold set mở rộng cho người dùng làm sau | Có |

Lý do chưa đổi default:

- Bộ 40 case hiện tại còn nhỏ, dễ tối ưu quá sát benchmark.
- Candidate tốt nhất có latency cao hơn baseline đáng kể.
- Cần regression test rộng hơn trước khi đưa vào pipeline chính.
- Gold set mở rộng chưa được bổ sung.

---

## 7. Rủi ro còn lại

| Rủi ro | Mức độ | Ghi chú |
|---|---|---|
| Overfit 40 case | Cao | Cần gold set mở rộng sau cùng |
| Latency graph + E5 | Trung bình | P95 khoảng `208 ms` trên demo local |
| Thiếu căn cứ multi-hop | Trung bình | Một số case vẫn chỉ match một phần chunk liên quan |
| Metadata hiệu lực còn tối thiểu | Trung bình | Mới bổ sung nhóm ưu tiên, chưa phủ toàn corpus |
| Chưa nối Phase 4 vào production path | Thấp | Chủ ý giữ trong research script |

---

## 8. Hướng tiếp theo

Thứ tự khuyến nghị:

1. Giữ nguyên `bm25_safe_router` làm default.
2. Dùng `rerank_bm25_safe_top50` làm candidate chi phí thấp để viết regression test tiếp theo.
3. Giữ `graph_bm25_e5_safe_full_top20` làm candidate metric tốt nhất để phân tích các case multi-hop.
4. Không mở rộng gold set trong nhánh kỹ thuật hiện tại; người dùng sẽ nghiên cứu và bổ sung sau cùng.
5. Sau khi gold set mở rộng xong, chạy lại toàn bộ benchmark rồi mới quyết định có đổi default hay không.

Lệnh tái lập Phase 4:

```powershell
py -3 -m traffic_eval.retrieval.phase4_retrieval --top-k 10 --include-e5 --e5-device cuda --e5-batch-size 4 --e5-no-progress --e5-local-files-only --out-dir data/laws/eval/research/phase4_reranker_demo
```

---

## 9. Liên kết tài liệu

| Nội dung | File |
|---|---|
| Báo cáo research chi tiết E5/Phase 4 | `docs/04-research-eval/traffic-rag-research-tong-ket-danh-gia-dinh-huong-e5-base-phase-4.md` |
| Kế hoạch next step E5-base/Phase 4 | `docs/04-research-eval/traffic-rag-research-ke-hoach-next-step-e5-base-phase-4.md` |
| Báo cáo Phase 1-3 | `docs/04-research-eval/traffic-rag-bao-cao-ket-qua-kiem-tra-phase-1-3.md` |
| Phase 4 summary sinh tự động | `data/laws/eval/research/phase4_reranker_demo/phase4_retrieval_summary.md` |
