# Kế hoạch chuẩn hóa ngôn ngữ tự nhiên → hành vi pháp lý

**Trạng thái:** chuẩn bị triển khai  
**Phạm vi:** Corpus v2 + BE production runtime + FE clarification contract  
**Mục tiêu:** xử lý được cách nói đời thường như “bốc đầu”, “kẹp ba”, “lạng lách”, nhưng vẫn chỉ trả lời khi có nguồn luật đã xác minh.

## 1. Vấn đề hiện tại

Parser hiện nhận diện chủ yếu bằng từ khóa. Khi câu có loại xe nhưng hành vi chưa nằm trong danh sách intent, hệ thống có thể nhầm thành `needs_clarification` hoặc hỏi lại dữ kiện đã có.

Ví dụ:

```text
bốc đầu xe máy
→ nhận diện được vehicle_type=motorcycle
→ chưa nhận diện được violation_type
→ hỏi lại loại phương tiện hoặc trả lỗi clarification
```

Đây là lỗi phân loại giữa ba trạng thái khác nhau:

- `out_of_scope`: chắc chắn ngoài phạm vi giao thông/pháp luật.
- `recognized_but_unmapped`: có vẻ là hành vi giao thông nhưng chưa có mapping pháp lý đã review.
- `needs_clarification`: đã biết hành vi, chỉ còn thiếu slot cần thiết.

## 2. Kiến trúc mục tiêu

```text
Natural-language query
  → scope detector
  → legal intent normalization
  → entity/slot extraction
  → issue decomposition
  → registry-constrained retrieval
  → evidence/source verification
  → answer | clarification | unmapped fallback | refusal
```

LLM chỉ được đề xuất intent chuẩn hóa. Runtime chỉ chấp nhận intent nếu intent đó tồn tại trong registry và có chunk nguồn hợp lệ.

## 3. Legal intent registry

Tạo registry versioned, dùng chung cho parser, retriever và benchmark:

```json
{
  "intent_id": "one_wheel_vehicle_operation",
  "label_vi": "Điều khiển xe chạy bằng một bánh",
  "aliases": ["bốc đầu", "chạy một bánh", "đi một bánh"],
  "vehicle_types": ["motorcycle"],
  "source_chunk_ids": ["ND-168-2024::dieu_7::khoan_10::diem_b::0180"],
  "source_law": "ND-168-2024",
  "status": "reviewed",
  "confidence_policy": {"min_llm": 0.85, "require_source": true}
}
```

Registry tối thiểu đợt đầu:

1. `one_wheel_vehicle_operation` — bốc đầu/chạy một bánh.
2. `excess_passengers` — kẹp ba/chở quá người.
3. `weaving_swerve` — lạng lách, đánh võng.
4. `wrong_direction` — đi ngược chiều.
5. `no_helmet` — không đội mũ bảo hiểm.
6. `dangerous_overtaking` — tạt đầu/vượt nguy hiểm.
7. `alcohol_driving` — say/rượu bia khi lái xe.
8. `red_light_violation` — vượt đèn đỏ.

Mỗi intent phải có ít nhất một chunk nguồn, điều khoản, loại phương tiện và test paraphrase.

## 4. Các giai đoạn triển khai

### P0 — Đóng băng hợp đồng và dữ liệu

- Xác định schema `LegalIntentCandidate`.
- Bổ sung trạng thái `recognized_but_unmapped` vào response/meta.
- Không thay đổi hành vi production hiện tại nếu feature flag tắt.
- Viết test cho clarification payload: mọi `needs_clarification` đều có `clarification.question`.

### P1 — Xây registry và alias

- Tạo file registry versioned trong `data/laws/eval` hoặc `traffic_rag/query_understanding/registry`.
- Trích các chunk nguồn từ corpus v2.
- Gắn alias tiếng Việt có dấu/không dấu, tiếng lóng và biến thể chính tả.
- Review thủ công các mapping có rủi ro cao.

### P2 — Chuẩn hóa query

- Thêm bước `normalize_legal_intent(query)` sau parser từ khóa.
- Ưu tiên rule/alias deterministic.
- Chỉ gọi Gemini khi rule không đủ rõ.
- Gemini phải trả JSON strict: `intent_id`, `vehicle_type`, `confidence`, `evidence_terms`.
- Reject candidate nếu `intent_id` không có trong registry.

### P3 — Nối vào planner và retrieval

- Cho planner nhận `normalized_intent`.
- Query retrieval dùng cả alias đời thường và tên pháp lý chuẩn.
- Filter theo `vehicle_type`, `intent_id`, `doc_id` khi registry có ràng buộc.
- Chỉ đưa chunk đã registry-approved vào evidence context.

### P4 — Xử lý trạng thái chưa map

Khi query có tín hiệu giao thông nhưng chưa có mapping:

```json
{
  "status": "recognized_but_unmapped",
  "answer": "Mình nhận diện đây là hành vi giao thông nhưng chưa có điều khoản đã xác minh để kết luận riêng.",
  "next_step": "Bổ sung intent vào registry hoặc hỏi lại bối cảnh."
}
```

Không hỏi lại loại phương tiện nếu câu hỏi đã nêu rõ loại xe.

### P5 — Benchmark

Tạo bộ benchmark theo intent:

- 10–20 paraphrase mỗi intent.
- Có dấu, không dấu, teencode nhẹ, tiếng lóng, câu thiếu chủ ngữ.
- Câu ngoài phạm vi giao thông.
- Câu có nhiều hành vi trong một lượt.
- Câu thiếu slot thật sự.

Đo riêng:

```text
scope precision/recall
intent normalization accuracy
vehicle/slot extraction accuracy
registry mapping precision
retrieval recall@5
citation precision
clarification correctness
recognized-but-unmapped precision
end-to-end pass rate
```

### P6 — Rollout

- Shadow mode 7 ngày trên production.
- So sánh parser cũ và normalized-intent parser.
- Chỉ promote intent có mapping precision ≥ 95% và citation pass ≥ 95% trên holdout.
- Feature flags:
  - `TRAFFIC_RAG_INTENT_NORMALIZATION_ENABLED`
  - `TRAFFIC_RAG_INTENT_NORMALIZATION_SHADOW`
  - `TRAFFIC_RAG_INTENT_NORMALIZATION_KILL_SWITCH`
- Nếu provider lỗi hoặc confidence thấp, fallback về parser cũ/safe response.

## 5. Tiêu chí nghiệm thu

1. “Bốc đầu xe máy” không còn báo thiếu nội dung clarification.
2. Query này được map tới Điều 7 Nghị định 168 với citation hợp lệ.
3. “Kẹp ba”, “lạng lách”, “đi ngược chiều” được nhận diện đúng hoặc trả `recognized_but_unmapped`, không bị gán nhầm `out_of_scope`.
4. Query ngoài phạm vi vẫn bị chặn an toàn.
5. Không citation ngoài context và không câu trả lời có claim không được evidence hỗ trợ.
6. Toàn bộ test backend pass ổn định tối thiểu 3 lần liên tiếp.
7. Có báo cáo trước/sau: parser accuracy, retrieval recall, citation precision, clarification rate và latency.

## 6. Rủi ro và cách kiểm soát

| Rủi ro | Kiểm soát |
|---|---|
| LLM map nhầm tiếng lóng | Registry allow-list + confidence threshold |
| Map đúng intent nhưng sai phương tiện | Vehicle constraint trong registry |
| Chunk nguồn thiếu/không hợp lệ | Evidence gate + source verifier |
| Hỏi lại slot đã có | Slot provenance từ query và parser |
| Tăng latency do gọi LLM | Rule-first, cache theo query chuẩn hóa |
| Intent mới làm hỏng intent cũ | Holdout regression + kill switch |

## 7. Thứ tự thực hiện ngay

1. Hoàn thiện response contract `recognized_but_unmapped`.
2. Tạo registry 8 intent đợt đầu.
3. Map và test “bốc đầu xe máy” trước.
4. Thêm 20 paraphrase vào gold benchmark.
5. Chạy shadow benchmark với Gemini.
6. Chỉ sau khi đạt ngưỡng mới bật canary production.

## 8. Kiến trúc hybrid đã phản biện

Không gọi Gemini hai tầng cho mọi request. Router quyết định đường đi:

```text
Query
  → deterministic parser
      ├─ confidence cao + intent reviewed → RAG trực tiếp
      ├─ confidence vừa/thấp → Gemini intent layer
      └─ ngoài phạm vi rõ → safe response
  → normalized intent + evidence retrieval
  → Gemini legal answer layer
  → source verifier
```

### Quy tắc gọi Gemini tầng intent

Chỉ gọi khi có ít nhất một điều kiện:

- câu đời thường/tiếng lóng chưa có alias deterministic;
- parser nhận diện domain nhưng chưa có `violation_type`;
- nhiều hành vi trong một câu;
- thiếu cấu trúc hoặc có đại từ/bối cảnh hội thoại;
- confidence parser dưới ngưỡng canary.

Không gọi khi câu đã khớp intent reviewed và đủ slot. Điều này giảm latency, quota và lỗi lan truyền.

### Hợp đồng tầng intent

Tầng intent chỉ trả JSON, không trả câu trả lời pháp luật:

```json
{
  "scope": {"domain": "traffic_law", "confidence": 0.0},
  "intent": {"canonical": "", "confidence": 0.0, "status": "reviewed|unmapped|uncertain"},
  "facts": {},
  "missing_slots": [],
  "alternatives": [],
  "corpus_coverage": "expected|unknown|missing"
}
```

Backend chỉ chấp nhận `canonical` nếu nằm trong registry hoặc chuyển sang `recognized_but_unmapped`; không cho model tự tạo citation.

### Ma trận thử nghiệm hybrid

| Nhóm | Ví dụ | Đường kỳ vọng |
|---|---|---|
| Rõ/rule-first | “xe máy vượt đèn đỏ phạt bao nhiêu” | parser → RAG |
| Tiếng lóng | “bốc đầu xe máy phạt mấy” | parser/intent → RAG |
| Nhiều hành vi | “bốc đầu rồi vượt đèn đỏ” | intent → decompose → RAG từng issue |
| Thiếu dữ kiện | “say rồi lái xe có sao không” | intent → trả các nhóm chung |
| Ngoài phạm vi | “thời tiết hôm nay” | scope safe response |
| Có vẻ pháp lý nhưng chưa map | “độ pô có bị phạt không” | recognized_but_unmapped nếu thiếu source |

### Chỉ số nghiệm thu thử nghiệm

- Intent exact/acceptable match ≥ 90% trên holdout tự nhiên.
- Scope precision ≥ 95%.
- Không hỏi lại slot đã xuất hiện rõ trong câu ≥ 98%.
- Citation precision = 100% trên các câu được trả mức phạt.
- Rule-first latency p95 thấp hơn đường Gemini ít nhất 30%.
- Gemini intent fallback không làm tăng unsupported/refusal rate quá 2 điểm phần trăm.

### Kết quả cần lưu

Mỗi run phải lưu JSON/Markdown gồm:

- query gốc;
- parser output;
- có gọi Gemini hay không;
- normalized intent và confidence;
- retrieved chunk IDs;
- source verdict;
- latency/token theo tầng;
- lỗi phân loại và quyết định sửa registry.

## Tài liệu tham khảo

- LegalBench — benchmark 162 tác vụ suy luận pháp lý: <https://papers.neurips.cc/paper_files/paper/2023/hash/89e44582fd28ddfea1ea4dcb0ebbf4b0-Abstract-Datasets_and_Benchmarks.html>
- LawBench — đánh giá nhớ, hiểu và áp dụng kiến thức luật: <https://arxiv.org/abs/2309.16289>
- LexGLUE — benchmark legal language understanding: <https://aclanthology.org/2022.acl-long.297/>
- JEC-QA — legal-domain question answering: <https://ojs.aaai.org/index.php/AAAI/article/view/6519>
- LARIN — tách quyết định khi nào truy hồi, truy hồi gì và dùng evidence thế nào: <https://www.mdpi.com/2079-9292/15/14/2996>

## 9. Hướng cải thiện sau benchmark 63 câu

### Ưu tiên 1 — Cascade/rule-first

Không gọi Gemini cho query đã khớp intent reviewed. Chỉ gọi fallback khi parser không đủ tin cậy, có tiếng lóng hoặc nhiều hành vi. Đây là mô hình cascade; các nghiên cứu query routing cho RAG cho thấy score-threshold routing có thể giữ chất lượng trong khi giảm latency/cost ([Query Routing for RAG](https://arxiv.org/abs/2505.23052), [Cascadia](https://proceedings.iclr.cc/paper_files/paper/2026/hash/b76105b94a8c1286c860ad885ec588f0-Abstract-Conference.html)).

### Ưu tiên 2 — Giảm thinking cho tầng intent

Tầng intent là classification/extraction, không phải reasoning pháp lý. Gemini documentation xác nhận thinking mặc định có thể làm tăng mạnh latency và token; nên dùng thinking thấp/tắt cho tầng này, trong khi giữ mức cao hơn cho tầng answer khi cần ([Gemini troubleshooting](https://ai.google.dev/gemini-api/docs/troubleshooting), [Thinking guide](https://ai.google.dev/gemini-api/docs/generate-content/thinking?authuser=09)). Outlier 155 giây trong benchmark là tín hiệu phải đặt hard timeout và ngân sách suy luận riêng.

### Ưu tiên 3 — Schema-constrained output

JSON mode chỉ giúp tạo JSON, không bảo đảm đúng schema. Structured/constrained decoding dùng JSON Schema/grammar để giới hạn token hợp lệ và giảm malformed output; schema nên nhỏ, cố định và được cache ([Structured Outputs](https://openai.com/index/introducing-structured-outputs-in-the-api/), [JSONSchemaBench](https://openreview.net/pdf/87f0994dff5f854cb02110866e3c61a8e14c80f2.pdf)). Với provider không hỗ trợ strict schema, giữ validator hiện tại nhưng thêm repair một lần và fallback deterministic.

### Ưu tiên 4 — Query rewriting có ràng buộc

Không cho Gemini tự phát minh intent. Cho phép nó sinh `normalized_behavior` và alias truy hồi, sau đó giới hạn bằng registry/chunk evidence. Các hệ thống legal RAG như LR2/LARIN dùng query rewriting để đưa câu hỏi đời thường vào legal query space, nhưng vẫn tách bước truy hồi và kiểm chứng ([LR2](https://journals.sagepub.com/doi/epdf/10.3233/FAIA251614), [LARIN](https://www.mdpi.com/2079-9292/15/14/2996)).

### Ưu tiên 5 — Tách metric lỗi

Không gộp semantic error, schema error, retrieval error và citation error. Báo cáo phải có:

```text
scope/intent accuracy
schema-valid rate
registry-mapping precision
retrieval recall@k
citation precision
clarification correctness
p50/p95/p99 latency
token/request
```

### Lộ trình thực tế cho VPS 2-2-40

1. Rule-first + cache intent (đã triển khai).
2. Hard timeout intent 8–10 giây, tối đa một attempt (đã triển khai một phần).
3. Chọn model Flash Lite/thinking thấp cho intent; model mạnh hơn chỉ dùng answer khó.
4. Warm-up schema/prompt khi process khởi động.
5. Cache theo folded query + conversation context hash.
6. Chỉ promote intent có semantic accuracy ≥95%, schema-valid ≥99%, citation precision 100% và p95 <10 giây.

Không nên dùng model lớn để suy luận toàn bộ case. Model lớn chỉ nên xử lý những query mà deterministic parser và registry không giải quyết được.
