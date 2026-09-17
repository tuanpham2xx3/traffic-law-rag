import json

import yaml

from scripts.build_sealed_holdout_v2_candidate import build_candidate
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS


def test_orchestrator_excludes_sources_and_requires_exact_quota(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text("\n".join(json.dumps(row) for row in [
        {"chunk_id": "old", "doc_id": "D", "article_path": {"article": "1", "clause": "1"}},
        {"chunk_id": "sibling", "doc_id": "D", "article_path": {"article": "1", "clause": "1"}},
        {"chunk_id": "fresh", "doc_id": "E", "article_path": {"article": "2", "clause": "1"}},
    ]) + "\n", encoding="utf-8")
    observed = tmp_path / "observed.yaml"
    observed.write_text(yaml.safe_dump({"cases": [{"id": "x", "question": "old question", "expected_citations": ["old"]}]}), encoding="utf-8")
    calls = []

    def fake_runner(argv):
        calls.append(argv)
        assert "old" in argv and "D|1|1" in argv
        out = tmp_path / "candidate" / "provisional.yaml"
        out.parent.mkdir(exist_ok=True)
        out.write_text(yaml.safe_dump({"cases": [{"question_type": k} for k, count in HOLDOUT_V2_QUOTAS.items() for _ in range(count)]}), encoding="utf-8")
        out.with_suffix(".run.json").write_text(json.dumps({"usage": {"total_tokens": 7}, "rejected": []}), encoding="utf-8")
        return 0

    build_candidate(chunks=chunks, observed=[observed], out_dir=tmp_path / "candidate", seed=1,
                    model="fixture", runner=fake_runner)
    assert calls
    assert json.loads((tmp_path / "candidate" / "generation-run.json").read_text())["usage"]["total_tokens"] == 7
