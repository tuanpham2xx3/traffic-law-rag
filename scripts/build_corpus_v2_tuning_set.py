"""Build the profile-free corpus-v2 dev/validation tuning benchmark."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_corpus_v2_sealed_holdout import (  # noqa: E402
    DEFAULT_CORPUS,
    DEFAULT_DECISIONS,
    case_citations,
    load_decisions,
    resolved_profile_targets,
    select_cases,
    sha256_file,
)
from traffic_corpus.chunking.bm25 import build_bm25_index  # noqa: E402
from traffic_rag.runtime.retriever import load_jsonl  # noqa: E402


SOURCES = (
    Path("data/laws/workspace_v2/eval/gold_v2_legacy_import/dev.yaml"),
    Path("data/laws/workspace_v2/eval/gold_v2_legacy_import/validation.yaml"),
)
OUT_DIR = Path("data/laws/workspace_v2/eval/dev_validation_generalization_v1")


def main() -> int:
    decisions = load_decisions(DEFAULT_DECISIONS)
    chunks = load_jsonl(DEFAULT_CORPUS)
    index = build_bm25_index(chunks)
    corpus_ids = {str(row.get("chunk_id") or "") for row in chunks}
    targets = resolved_profile_targets(index)
    selected = []
    excluded = []
    for source in SOURCES:
        payload = yaml.safe_load(source.read_text(encoding="utf-8"))
        kept, dropped = select_cases(
            list(payload.get("cases") or []),
            decisions=decisions,
            corpus_ids=corpus_ids,
            profile_targets=targets,
        )
        selected.extend(kept)
        excluded.extend({**row, "source": str(source)} for row in dropped)
    if len({str(case.get("id") or "") for case in selected}) != len(selected):
        raise SystemExit("duplicate case id in tuning set")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gold_path = OUT_DIR / "gold.yaml"
    gold_path.write_text(
        yaml.safe_dump(
            {
                "schema_version": "2.0",
                "dataset_version": "corpus-v2-dev-validation-generalization-v1",
                "sealed": False,
                "cases": selected,
            },
            allow_unicode=True,
            sort_keys=False,
            width=120,
        ),
        encoding="utf-8",
        newline="\n",
    )
    manifest = {
        "schema_version": "corpus-v2-tuning-manifest-v1",
        "source_paths": [str(path) for path in SOURCES],
        "source_sha256": {str(path): sha256_file(path) for path in SOURCES},
        "corpus_path": str(DEFAULT_CORPUS),
        "corpus_sha256": sha256_file(DEFAULT_CORPUS),
        "gold_sha256": sha256_file(gold_path),
        "case_count": len(selected),
        "answerable_count": sum(bool(case.get("answerable", True)) for case in selected),
        "refusal_count": sum(not bool(case.get("answerable", True)) for case in selected),
        "citation_count": len({citation for case in selected for citation in case_citations(case)}),
        "profile_target_overlap_count": 0,
        "excluded": excluded,
    }
    (OUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
