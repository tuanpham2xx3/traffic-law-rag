# Corpus v2 final freeze

Release: `corpus-v2-20260923-final`

Trạng thái: `approved_for_demo`

## Phạm vi chốt

- 19 văn bản normative.
- 9 tài liệu biểu mẫu được giữ riêng, không đưa thẳng vào normative index.
- 582 semantic table facts đã duyệt.
- 5.612 chunks runtime.
- Retriever demo mặc định tiếp tục dùng BM25/safe-router; E5 là tín hiệu thử nghiệm, không thay thế mặc định.

## Benchmark cuối

| Bộ đo | Biến thể | Recall@10 | MRR@10 |
|---|---|---:|---:|
| Gold chung, 76 câu | BM25 full | 0,7895 | 0,6671 |
| Gold chung, 76 câu | BM25 safe-router | 0,6711 | 0,6143 |
| Smoke phí, 24 câu | BM25 safe-router | 0,9167 | 0,7348 |
| Smoke phí, 24 câu | Hybrid BM25 x2 + E5 | 0,9583 | 0,6802 |

Smoke phí chỉ kiểm tra khả năng index/retrieve các facts mới, không thay thế Gold do người viết.

## Định danh bất biến

- Release fingerprint: `53194527db6207d552d7c30186be4f08700ed3921418ae4a087c440b56e14f0d`
- Chunks SHA-256: `91cd81e86eec58b6aefc253f81b4fc27ea3b6c8cf420745515742519a0ca550c`
- BM25 SHA-256: `f2c4fa6fce6483e8ccd6f2045a6e489f2e160ccb160ffe75c2feaae39c6625f6`
- Lookup SHA-256: `1ecc506c4c5754544cebaddf68da627c5d8ef2c1409482b6e7c8be4633201fcd`

Mọi thay đổi corpus sau mốc này phải tạo version/fingerprint mới và chạy lại cùng cổng benchmark; không sửa trực tiếp release đã chốt.
