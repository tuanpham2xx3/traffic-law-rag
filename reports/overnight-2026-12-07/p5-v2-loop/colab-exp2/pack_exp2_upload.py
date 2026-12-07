"""Lightweight stdlib packer for colab-exp2 payload (<=25MB chunks). ZERO heavy imports."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import zipfile

REPO_ROOT = Path(__file__).resolve().parents[4]
OUT_DIR = Path(__file__).resolve().parent / "upload_parts_lite"

BUNDLE_REL = Path("reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5")
RUNS_JSON_REL = Path("reports/train431-learning-curve-v1/anchoring-v1/colab-result-2026-12-04/extracted/anchored-runs/runs.json")
ITER2_REPLAY_REL = Path("reports/overnight-2026-12-07/p5-v2-loop/iter2-replay/extracted/step0_replay/runtime_replay_scored.jsonl")
ITER2_SUM_REL = Path("reports/overnight-2026-12-07/p5-v2-loop/iter2-replay/extracted/step0_replay/replay_step0_summary.json")
REPLAY_CANON_REL = Path("reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/runtime_replay_920_canon.jsonl")
S431_CACHE_REL = Path("reports/overnight-2026-12-07/colab-p5/train431_teacher_cache.jsonl")
S431_SUM_REL = Path("reports/overnight-2026-12-07/colab-p5/step0_summary.json")
SCRIPTS_REL = Path("reports/overnight-2026-12-07/p5-v2-loop/scripts")

EVAL_DIRS_OR_FILES = [
    Path("traffic_rag"),
    Path("traffic_eval"),
    Path("traffic_corpus"),
    Path("tools/__init__.py"),
    Path("tools/eval"),
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
    Path("evals/gold/schema-v2.yaml"),
    Path("evals/gold/taxonomy.yaml"),
    Path("evals/workflow/gold-authoring.yaml"),
    Path("data/laws/runtime/corpus/current"),
    Path("data/laws/eval/gold-expanded-approved-v1/cases.json"),
    Path("data/laws/metadata"),
    Path("config/clarification_intents.yaml"),
    Path("config/commercial/catalog.json"),
]


def _is_forbidden(rel_posix: str) -> bool:
    low = rel_posix.lower()
    if "evals/gold/test.yaml" in low or "evals/gold/sealed" in low:
        return True
    if "__pycache__" in low or low.endswith(".pyc"):
        return True
    if "bundle-v5/" in low and ("test" in low or "gold" in low):
        return True
    if low.endswith("bundle-v5/base-model/model.safetensors"):
        return True
    return False


def add_tree(zf: zipfile.ZipFile, src_rel: Path, arc_prefix: str) -> int:
    src = REPO_ROOT / src_rel
    if not src.exists():
        raise FileNotFoundError(f"Missing required path: {src}")
    count = 0
    if src.is_file():
        arc = f"{arc_prefix}/{src_rel.as_posix()}" if arc_prefix else src_rel.as_posix()
        assert not _is_forbidden(arc), f"Forbidden file: {arc}"
        zf.write(src, arc)
        return 1
    for p in sorted(src.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(REPO_ROOT).as_posix()
        if _is_forbidden(rel):
            continue
        arc = f"{arc_prefix}/{rel}" if arc_prefix else rel
        zf.write(p, arc)
        count += 1
    return count


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in list(OUT_DIR.glob("p5_exp2_payload.part*")) + [OUT_DIR / "p5_exp2_payload.parts.json"]:
        if old.exists():
            old.unlink()

    zip_path = OUT_DIR / f"exp2_tmp_{os.getpid()}.zip"
    total_files = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel in EVAL_DIRS_OR_FILES:
            total_files += add_tree(zf, rel, "repo")
        total_files += add_tree(zf, BUNDLE_REL, "repo")
        total_files += add_tree(zf, RUNS_JSON_REL, "repo")
        for p in sorted((REPO_ROOT / SCRIPTS_REL).glob("*.py")):
            arc = f"repo/{SCRIPTS_REL.as_posix()}/{p.name}"
            zf.write(p, arc)
            total_files += 1

        # Pre-scored replay + S431 + iter2 R1 warmstart caches (r1_warmstart rebuilt on Colab GPU)
        zf.write(REPO_ROOT / REPLAY_CANON_REL, "data/runtime_replay_920_canon.jsonl")
        zf.write(REPO_ROOT / S431_CACHE_REL, "data/train431_teacher_cache.jsonl")
        zf.write(REPO_ROOT / S431_SUM_REL, "data/step0_summary.json")
        zf.write(REPO_ROOT / ITER2_REPLAY_REL, "data/iter2_runtime_replay_scored.jsonl")
        zf.write(REPO_ROOT / ITER2_SUM_REL, "data/iter2_replay_step0_summary.json")
        total_files += 5

        # Exp2 remote scripts (+ read-only reuse of iter3 score_replay helper)
        exp2_dir = Path(__file__).resolve().parent
        for name in ("colab_exp2_train.py", "colab_exp2_soup_and_eval.py"):
            zf.write(exp2_dir / name, f"scripts/{name}")
            total_files += 1
        score_helper = REPO_ROOT / "reports/overnight-2026-12-07/p5-v2-loop/iter3-colab/colab_iter3_score_replay.py"
        zf.write(score_helper, "scripts/colab_iter3_score_replay.py")
        total_files += 1

    data = zip_path.read_bytes()
    chunk_size = 2 * 1024 * 1024
    parts: list[str] = []
    for idx in range(0, len(data), chunk_size):
        pname = f"p5_exp2_payload.part{len(parts):03d}"
        (OUT_DIR / pname).write_bytes(data[idx : idx + chunk_size])
        parts.append(pname)

    meta = {
        "total_files": total_files,
        "zip_bytes": len(data),
        "zip_mb": round(len(data) / (1024 * 1024), 2),
        "sha256": hashlib.sha256(data).hexdigest(),
        "parts": parts,
        "locked_test_excluded": True,
    }
    (OUT_DIR / "p5_exp2_payload.parts.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    zip_path.unlink()
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
