# Traffic-RAG - Audit wiring C1 cũ (Superseded)

Ngày thực hiện: 2026-06-27.

## Phạm vi

Audit này thuộc định nghĩa C1 cũ, khi workflow yêu cầu production runtime wiring
trước khi chạy variant. Quyết định đó đã được supersede sau khi xác nhận C1 chỉ
phục hồi research runtime control.

## Kết quả audit

- Workspace không có các thư mục runtime được tài liệu tham chiếu: `source/`,
  `api/`, `app/`.
- `pyproject.toml` chỉ đóng gói ingestion, chunking, research và embedding.
- Không có Python entrypoint ngoài research/test tham chiếu `bm25_safe_router`.
- `research/answer_generation.py` dùng `bm25_baseline`.

Vì vậy, nhãn “production control” hiện là trạng thái lịch sử/research governance,
không phải một production runtime có thể xác minh trong workspace này.

## Quyết định lịch sử

- C1 cũ từng dừng fail-closed tại `C1-R0`.
- Không chạy R1-R3.
- Số variants đã dùng: `0/6`.
- Không thay default/runtime.
- Terminal decision: `benchmark_invalid` đối với production wiring.
- Kết luận này không còn chặn C1/C2 mới.

## Artifact

Toàn bộ log và report nằm tại:

`data/laws/eval/research/c1_production_control_recovery/c1_r0/`

Bao gồm manifest, input hashes, baseline report, router-loss cases, wiring audit,
CI gate, registry, campaign log và decision.

## Trạng thái mới

Research benchmark vẫn hợp lệ và ghi nhận 9 case baseline all-support pass nhưng
safe-router fail. Tuy nhiên, kết quả này không thể dùng để promote production khi
runtime đích không tồn tại trong workspace.

C1 được restart từ R0 theo
`docs/06-campaigns/traffic-rag-c1-research-control-recovery-plan.md`, với runtime đích là
`traffic_eval.retrieval.ablation.search_variant`. Production integration được tách
thành campaign sau C1/C2.
