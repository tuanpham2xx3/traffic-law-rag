"""Pack lightweight code + runtime corpus + Expanded90/val70 eval files (NO locked test!) for Colab Gate 1+2."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[4]
OUT = REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "iter3-colab" / "upload_parts"


def add_tree(zf: zipfile.ZipFile, src_dir: Path, prefix: str) -> None:
    for p in sorted(src_dir.rglob("*")):
        if not p.is_file():
            continue
        if "__pycache__" in p.parts or p.suffix in {".pyc", ".pyo"}:
            continue
        zf.write(p, f"{prefix}/{p.relative_to(src_dir).as_posix()}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    zip_path = OUT / "p5_iter3_eval.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        add_tree(zf, REPO_ROOT / "traffic_rag", "traffic_rag")
        add_tree(zf, REPO_ROOT / "traffic_corpus", "traffic_corpus")
        add_tree(zf, REPO_ROOT / "traffic_eval", "traffic_eval")
        add_tree(zf, REPO_ROOT / "tools" / "eval", "tools/eval")
        if (REPO_ROOT / "tools" / "__init__.py").is_file():
            zf.write(REPO_ROOT / "tools" / "__init__.py", "tools/__init__.py")
        add_tree(zf, REPO_ROOT / "data" / "laws" / "runtime" / "corpus" / "current", "data/laws/runtime/corpus/current")
        add_tree(zf, REPO_ROOT / "data" / "laws" / "runtime" / "legal_index" / "current", "data/laws/runtime/legal_index/current")
        add_tree(zf, REPO_ROOT / "data" / "laws" / "metadata", "data/laws/metadata")
        zf.write(
            REPO_ROOT / "data" / "laws" / "eval" / "gold-expanded-approved-v1" / "cases.json",
            "data/laws/eval/gold-expanded-approved-v1/cases.json",
        )
        zf.write(REPO_ROOT / "evals" / "gold" / "dev.yaml", "evals/gold/dev.yaml")
        zf.write(REPO_ROOT / "evals" / "gold" / "validation.yaml", "evals/gold/validation.yaml")
        zf.write(
            REPO_ROOT / "reports" / "train431-learning-curve-v1" / "anchoring-v1" / "colab-result-2026-12-04" / "extracted" / "anchored-runs" / "runs.json",
            "reports/train431-learning-curve-v1/anchoring-v1/colab-result-2026-12-04/extracted/anchored-runs/runs.json",
        )
        for script_name in ("eval_gate1.py", "eval_gate2.py", "quantize_onnx.py"):
            zf.write(
                REPO_ROOT / "reports" / "overnight-2026-12-07" / "p5-v2-loop" / "scripts" / script_name,
                f"reports/overnight-2026-12-07/p5-v2-loop/scripts/{script_name}",
            )
    size = zip_path.stat().st_size
    sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    meta = {"file": zip_path.name, "size": size, "sha256": sha}
    (OUT / "p5_iter3_eval.meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
