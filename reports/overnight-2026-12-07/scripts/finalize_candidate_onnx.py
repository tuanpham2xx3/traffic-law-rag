import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker

out_dir = Path("reports/overnight-2026-12-07/candidate-onnx")
mg_path = out_dir / "model-int8-mg.onnx"
final_int8 = out_dir / "model-int8.onnx"
shutil.move(str(mg_path), str(final_int8))

for tmp in ("model-int8-perchannel.onnx", "model-fp32-prep.onnx"):
    p = out_dir / tmp
    if p.exists():
        p.unlink()

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

tracked_files = [
    "config.json",
    "model-int8.onnx",
    "sentencepiece.bpe.model",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
]
manifest = {
    "schema_version": "model-manifest-v1",
    "model_id": "legal-reranker-p5-a1-3-epoch1-int8",
    "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "model_file": "model-int8.onnx",
    "quantization": "dynamic_qint8_per_channel_matmul_gather_pre_processed",
    "source_checkpoint": "reports/overnight-2026-12-07/colab-p5/checkpoints/A1_3_sharper_distill-epoch1",
    "teacher_model": "BAAI/bge-reranker-v2-m3 (TRAIN431-only teacher logits)",
    "locked_test_read": False,
    "model_promoted": False,
    "test_open_authorized": False,
    "tokenizer_files": [f for f in tracked_files if f != "model-int8.onnx"],
    "files": [
        {
            "path": fname,
            "sha256": sha256_file(out_dir / fname),
            "size_bytes": (out_dir / fname).stat().st_size,
        }
        for fname in tracked_files
    ],
}
(out_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

# Smoke test with production OnnxCrossEncoderReranker (read-only)
reranker = OnnxCrossEncoderReranker(final_int8, tokenizer_dir=out_dir, batch_size=4, max_length=384, intra_op_threads=2)
scores = reranker.score(
    "Xe mô tô vượt quá tốc độ trên 20 km/h bị phạt bao nhiêu?",
    [
        "Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với người điều khiển xe chạy quá tốc độ quy định trên 20 km/h.",
        "Quy định về giấy phép lái xe hạng A1 và thời hạn sử dụng.",
    ],
)
assert len(scores) == 2 and scores[0] > scores[1], f"unexpected smoke scores: {scores}"
print("MANIFEST written. model-int8.onnx SHA256:", manifest["files"][1]["sha256"])
print("Production OnnxCrossEncoderReranker smoke scores:", scores)
