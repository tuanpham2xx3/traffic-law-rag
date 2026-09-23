from __future__ import annotations

import json
from pathlib import Path

from scripts.build_corpus_v2_candidate import build_candidate


def test_candidate_build_emits_runtime_lookup_and_stats(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    documents = workspace / "documents"
    normative = documents / "normative"
    forms = documents / "forms_raw"
    tables = documents / "tables_semantic"
    pending = workspace / "review" / "pending"
    normative.mkdir(parents=True)
    forms.mkdir(parents=True)
    tables.mkdir(parents=True)
    pending.mkdir(parents=True)
    (normative / "DOC.md").write_text(
        "---\ndoc_id: DOC\nallowed_for_normative_index: true\n---\n\n## Điều 1. Nội dung\n\n1. Quy định thử.\n",
        encoding="utf-8",
    )
    (tables / "approved_table_facts.jsonl").write_text("", encoding="utf-8")
    (pending / "table_facts_pending.jsonl").write_text("", encoding="utf-8")

    manifest = build_candidate(workspace=workspace, repo_root=tmp_path, output_root=workspace / "build")

    lookup = Path(manifest["candidate_lookup"])
    stats = Path(manifest["candidate_stats"])
    assert lookup.is_file()
    assert stats.is_file()
    assert json.loads(stats.read_text(encoding="utf-8"))["chunks"] == manifest["total_chunks"]
