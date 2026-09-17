from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
V2_FLOW_FILES = (
    ROOT / "scripts/audit_gold_v2_9router.py",
    ROOT / "scripts/remap_gold_v2_to_corpus_v2.py",
    ROOT / "scripts/build_corpus_v2_sealed_holdout.py",
    ROOT / "docs/03-corpus-data/corpus-v2/rag-v2-implementation-and-acceptance-plan.md",
)


def test_workspace_v2_flow_has_no_absolute_legacy_worktree_dependency():
    forbidden = ("C:/PROJECT/GP/", "C:\\PROJECT\\GP\\")
    for path in V2_FLOW_FILES:
        text = path.read_text(encoding="utf-8")
        assert not any(value in text for value in forbidden), path


def test_workspace_v2_candidate_is_distinct_from_legacy_corpus():
    legacy = ROOT / "data/laws/chunks/corpus_v1_chunks.jsonl"
    candidate = ROOT / "data/laws/workspace_v2/build/gold_audit_20260916/candidate/corpus_v1_chunks.jsonl"

    assert legacy.resolve() != candidate.resolve()
    assert legacy.read_bytes() != candidate.read_bytes()
