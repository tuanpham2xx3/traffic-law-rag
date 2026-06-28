# Traffic-RAG - Báo cáo kết quả kiểm tra Phase 1-3

Báo cáo này tổng hợp kết quả kiểm tra Phase 1, Phase 2, Phase 2.5 và Phase 3 sau khi chạy lại test, evaluator và các script research trên baseline `corpus_v1`.

---

## 1. Kết luận nhanh

| Hạng mục | Kết quả |
|---|---|
| Trạng thái Phase 1-3 | Đủ điều kiện chốt baseline hiện tại |
| Default retriever | Giữ `bm25_safe_router` |
| Phase 3 vector/hybrid | Không đưa vào default |
| Lý do không đổi default | Hybrid TF-IDF/LSA chỉ hòa metric baseline và có latency cao hơn |
| Hướng tiếp theo | Đo neural embedding thật hoặc chuyển sang reranker/graph-guided retrieval |

Quyết định: chốt `bm25_safe_router` làm baseline/default sau vòng kiểm tra này.

---

## 2. Thông tin lần chạy

| Trường | Giá trị |
|---|---|
| Ngày chạy | 2026-06-04 |
| Người chạy | Codex |
| Commit | `c614ab9` |
| Python | `Python 3.12.10` |
| Corpus artifact | `data/laws/chunks/corpus_v1_chunks.jsonl` |
| Corpus SHA-256 | `27df439013abb60497f98e4e0ff50113800ebcc85427f1814cde33ace7ba9342` |
| Số chunk | `4076` |
| Số `doc_id` | `7` |
| Manifest source entries | `8` |

---

## 3. Lệnh đã chạy

```powershell
py -3 -m pytest -q
py -3 -m traffic_corpus.chunking.eval --gold tests/fixtures/retrieval-gold-set.yaml --out-dir data/laws/eval --fail-under-recall-at-10 0.80
py -3 -m traffic_eval.retrieval.ablation
py -3 -m traffic_eval.retrieval.embedding_vector_ablation --methods tfidf_char lsa_char
py -3 -c "import json; from pathlib import Path; [json.loads(p.read_text(encoding='utf-8')) for p in Path('research').glob('*.ipynb')]; print('notebooks ok')"
py -3 -m tools.docs.build_docs_html
git diff --check
```

---

## 4. Kết quả test và artifact

| Gate | Kết quả | Ghi chú |
|---|---|---|
| Tài liệu MD/HTML Phase 1-3 | Pass | Các file chính tồn tại |
| Corpus/chunk/index đọc được | Pass | JSON/YAML đọc được |
| BM25 search smoke test | Pass | Query answerable trả kết quả không rỗng |
| Notebook JSON | Pass | In `notebooks ok` |
| Build docs HTML | Pass | `py -3 -m tools.docs.build_docs_html` không lỗi |
| Full test suite | Pass | `47 passed in 0.85s` |
| `git diff --check` | Pass | Không có whitespace error; chỉ có cảnh báo CRLF/LF |

---

## 5. Retrieval evaluator gốc

| Metric | Giá trị |
|---|---:|
| Cases | 16 |
| Passed | 13 |
| Recall@10 | 0.8125 |
| MRR@10 | 0.6250 |
| Empty result rate | 0.0000 |
| Threshold Recall@10 | 0.8000 |
| Gate | Pass |

Kết quả theo nhóm:

| Nhóm | Accuracy |
|---|---:|
| `vehicle_registration` | 1.000 |
| `license_points_recovery` | 1.000 |
| `sanctions` | 1.000 |
| `inspection` | 1.000 |
| `traffic_rules` | 0.333 |
| `road_infrastructure` | 0.667 |

---

## 6. Phase 2.5 research ablation

Script: `py -3 -m traffic_eval.retrieval.ablation`

| Metric của `bm25_safe_router` | Giá trị |
|---|---:|
| Cases | 40 |
| Any Recall@10 | 0.875 |
| All Recall@10 | 0.775 |
| Mean Chunk Recall@10 | 0.8167 |
| Supporting Doc Recall@10 | 0.950 |
| MRR@10 | 0.6536 |
| Empty result rate | 0.000 |

Kết luận Phase 2.5: `bm25_safe_router` vẫn là baseline local tốt nhất.

Artifact:

| File | Nội dung |
|---|---|
| `data/laws/eval/research/corpus_v1_research_ablation_report.json` | Report chi tiết |
| `data/laws/eval/research/corpus_v1_research_ablation_summary.md` | Summary metric |
| `data/laws/eval/research/corpus_v1_research_ablation_failures.md` | Failure cases |
| `data/laws/eval/research/corpus_v1_research_ablation_cases.csv` | Per-case CSV |

---

## 7. Phase 3 embedding/vector/hybrid

Script: `py -3 -m traffic_eval.retrieval.embedding_vector_ablation --methods tfidf_char lsa_char`

| Variant | All Recall@10 | Mean Chunk Recall@10 | Supporting Doc Recall@10 | MRR@10 | Avg latency |
|---|---:|---:|---:|---:|---:|
| `bm25_safe_router` | 0.775 | 0.8167 | 0.950 | 0.6536 | 11.984 ms |
| `hybrid_bm25_tfidf_char_safe_router` | 0.775 | 0.8167 | 0.950 | 0.6536 | 23.396 ms |

Gate Phase 3:

| Gate | Kết quả |
|---|---|
| Best overall | `bm25_safe_router` |
| Best Phase 3 candidate | `hybrid_bm25_tfidf_char_safe_router` |
| Candidate vượt All Recall@10 baseline | Fail |
| Candidate vượt Mean Chunk Recall@10 baseline | Fail |
| Supporting Doc Recall@10 không giảm | Pass |
| MRR@10 không giảm | Pass |
| Phase 3 passed | `False` |

Kết luận Phase 3: không thay default retriever vì vector/hybrid local chưa vượt `bm25_safe_router`.

Artifact:

| File | Nội dung |
|---|---|
| `data/laws/eval/research/phase3_embedding_vector_report.json` | Report chi tiết |
| `data/laws/eval/research/phase3_embedding_vector_summary.md` | Summary metric |
| `data/laws/eval/research/phase3_embedding_vector_failures.md` | Failure cases |
| `data/laws/eval/research/phase3_embedding_vector_cases.csv` | Per-case CSV |

---

## 8. Nhóm lỗi còn lại

| Nhóm | Vấn đề chính | Hướng xử lý |
|---|---|---|
| `traffic_rules` | Query định nghĩa/danh sách tìm đúng document nhưng sai exact chunk | Cải thiện routing theo Điều/Khoản hoặc rerank exact clause |
| `road_infrastructure` | Một số case retrieval gốc còn fail exact chunk | Bổ sung metadata/topic và kiểm tra chunk boundary |
| `validity_transition` | Query biểu mẫu/phôi cũ cần hiểu hiệu lực/chuyển tiếp | Thêm validity metadata và rule layer |
| `validity_action_required` | Query cần nhiều căn cứ Luật + Thông tư | Multi-hop retrieval hoặc graph-guided retrieval |
| `multi-hop` | Thiếu supporting chunks ở đăng ký xe, khôi phục điểm GPLX, kiểm định khí thải | Reranker, graph-guided retrieval hoặc query decomposition |

---

## 9. Quyết định

- Chốt Phase 1, Phase 2, Phase 2.5 và Phase 3 local baseline.
- Giữ `bm25_safe_router` làm default retriever.
- Không đưa TF-IDF/LSA dense hoặc hybrid local vào pipeline mặc định.
- Dùng các report vừa tái sinh làm baseline so sánh cho phase tiếp theo.

---

## 10. Next step

1. Chạy neural embedding thật, ưu tiên `intfloat/multilingual-e5-small`.
2. Nếu neural embedding không cải thiện multi-hop, chuyển sang Phase 4 reranker hoặc graph-guided retrieval.
3. Bổ sung validity metadata cho nhóm hiệu lực/chuyển tiếp.
4. Tăng coverage gold set cho `traffic_rules`, `road_infrastructure` và multi-hop.
