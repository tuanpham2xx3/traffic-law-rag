# Validation cuối

- Full suite sau code/counter/cache cuối:3457 passed in259.75s (4:19).
- Focused20 passed; có chồng lấn với full suite, không cộng số lượng.
- Original90 replay parity:true; guard64→69/90,numeric9→3,new rejections0.
- Hash của cả replayv1/v2 và integration manifest được kiểm lại, tất cả khớp.
- Cache rollback test qua luồng ProductionRuntime:flagfalse không tái dùng
  cache của flagtrue. Default flagfalse, không sửa môi trường live.
- Graph AST cuối:16301nodes,52270edges,506communities;9SQL bị skip vì thiếu
  tree_sitter_sql. Không gọi API semantic cho graph.
- Live health/live200,health/ready200. Không deploy hoặc restart BE/FE.
- Zero model/provider calls trong lượt sửa; không sửa Gold/answer/citation/corpus.

Implementation cuối dùng role_aware_numeric_guard_v2, kết hợp logic exact-span
v1 và counters nhất quán. Integration code được pin tại
replay90-v2/integration-manifest.json. Các file dirty unrelated không bị clean,
không được đưa vào commit trong lượt này. Không có commit mới.

Chưa nghiệm thu chất lượng tư vấn tổng quát hoặc toàn bộ FE/BE live. Các lỗi
claim–citation, phủ định, ngày tham chiếu và evidence-gap vẫn cần xử lý riêng.
