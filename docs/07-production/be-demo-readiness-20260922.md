# BE demo readiness — 2026-09-22

## Trạng thái

BE đủ điều kiện chạy demo có kiểm soát trên VPS.

## Đã kiểm tra

- `/health/ready`: `ok=true`, `warmed=true`.
- Supervisor: `traffic-rag-api RUNNING`.
- Runtime: `traffic-rag-production-runtime-v5`.
- Retriever: `bm25_safe_router`, candidate `routed_intent_rerank`.
- Source verifier: `phase7-source-verifier-v1`.
- Corpus fingerprint: `d621b74b564a8e20e3dce05511d3810ee1344e4145cf1f04b685b28550195ff8`.
- RF15 enabled; LLM slot assistant enabled; Gemini thinking level `low`.
- Legal candidate mode `serve` cho demo.

## Regression

```text
68 passed
```

## Intent đã có evidence profile

- Nồng độ cồn.
- Vượt đèn đỏ.
- Quá tốc độ.
- Chở quá số người/kẹp ba.
- Không đội mũ.
- Không xi-nhan.
- Đi ngược chiều.
- Đi vào cao tốc.
- Bốc đầu/chạy một bánh.
- Lạng lách/đánh võng.

## Hành vi chưa nên demo mức phạt cụ thể

Các query như “tạt đầu”, “độ pô” hoặc “làn khẩn cấp” có thể được nhận diện là traffic intent, nhưng nếu chưa có profile nguồn phù hợp thì hệ thống phải trả `recognized_but_unmapped`, không kết luận mức phạt.

## Lưu ý demo

- Câu hỏi quá rộng như “say rồi lái xe có sao không?” sẽ trả các nhóm mức phạt chính và yêu cầu bổ sung loại xe/nồng độ để chốt.
- Citation phải được mở từ kết quả để kiểm tra điều/khoản nguồn.
- Latency phụ thuộc Gemini; rule-first thường nhanh hơn intent fallback.
- Đây là bản demo tư vấn có dẫn chứng, không phải kết luận pháp lý chính thức.
