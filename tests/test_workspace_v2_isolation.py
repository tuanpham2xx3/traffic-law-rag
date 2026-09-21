from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
V2_FLOW_FILES = (
    ROOT / "scripts/audit_gold_v2_9router.py",
    ROOT / "scripts/remap_gold_v2_to_corpus_v2.py",
    ROOT / "scripts/build_corpus_v2_sealed_holdout.py",
    ROOT / "docs/03-corpus-data/corpus-v2/rag-v2-implementation-and-acceptance-plan.md",
)

EXECUTABLE_V2_ROOTS = (
    ROOT / "traffic_rag",
    ROOT / "traffic_corpus",
    ROOT / "config",
    ROOT / "deploy",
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


def test_runtime_and_deploy_code_do_not_reference_legacy_checkout():
    forbidden = ("C:/PROJECT/GP/", "C:\\PROJECT\\GP\\")
    source_suffixes = {".py", ".ps1", ".sh", ".yaml", ".yml", ".toml"}
    violations: list[str] = []
    for source_root in EXECUTABLE_V2_ROOTS:
        if not source_root.exists():
            continue
        for path in source_root.rglob("*"):
            if path.is_file() and path.suffix.lower() in source_suffixes:
                text = path.read_text(encoding="utf-8", errors="replace")
                if any(value in text for value in forbidden):
                    violations.append(str(path.relative_to(ROOT)))
    assert violations == []
