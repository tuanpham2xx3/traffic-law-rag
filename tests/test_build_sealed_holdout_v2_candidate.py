import json

import pytest
import yaml

from scripts.build_sealed_holdout_v2_candidate import build_candidate
from traffic_eval.holdout_v2.validation import HOLDOUT_V2_QUOTAS


def fixture_inputs(tmp_path):
    rows = [{"chunk_id": "old", "doc_id": "D", "page_start": 1, "article_path": {"article": "1", "clause": "1"}},
            {"chunk_id": "sibling", "doc_id": "D", "page_start": 1, "article_path": {"article": "1", "clause": "1"}},
            {"chunk_id": "rejected", "doc_id": "R", "page_start": 1, "article_path": {"article": "2", "clause": "1"}}]
    rows += [{"chunk_id": f"fresh-{i}", "doc_id": f"F-{i}", "page_start": 1,
              "article_path": {"article": "3", "clause": "1"}} for i in range(60)]
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    observed = []
    for directory, count in (("gold_scale_150", 150), ("sealed_holdout_v1", 26)):
        path = tmp_path / directory / "holdout.yaml"
        path.parent.mkdir()
        path.write_text(yaml.safe_dump({"cases": [{"id": f"{directory}-{i}", "question": f"seen {directory} {i}",
                                               "expected_citations": ["old"]} for i in range(count)]}), encoding="utf-8")
        observed.append(path)
    cases = []
    for i, category in enumerate(k for k, count in HOLDOUT_V2_QUOTAS.items() for _ in range(count)):
        cid = f"fresh-{i}"
        cases.append({"id": f"new-{i}", "split": "holdout_candidate",
                      "status": "provisional_ai_generated_holdout_candidate",
                      "question_type": category, "question": f"new question {i}",
                      "answerable": category != "insufficient_context", "expected_answer": "answer",
                      "required_facts": [{"text": "fact", "supported_by": [cid]}],
                      "expected_citations": [cid], "clarification_fields": ["vehicle"] if category == "insufficient_context" else [],
                      "covered_scenarios": ["car", "bike"] if category == "insufficient_context" else [],
                      "source_provenance": {"primary_chunk_id": cid, "source_group": f"F-{i}|3|1", "source_page": 1}})
    return chunks, observed, cases


def write_result(out_dir, cases, *, rejected=None):
    out_dir.mkdir(exist_ok=True)
    out = out_dir / "provisional.yaml"
    out.write_text(yaml.safe_dump({"cases": cases}), encoding="utf-8")
    out.with_suffix(".run.json").write_text(json.dumps({"usage": {"total_tokens": 7},
                                                          "rejected": rejected or []}), encoding="utf-8")


def argv_exclusions(argv):
    path = __import__("pathlib").Path(argv[argv.index("--exclusions-json") + 1])
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        "excluded_ids": payload.get("excluded_ids", []) + payload.get("citation_ids", []) + payload.get("profile_targets", []),
        "excluded_groups": payload.get("excluded_groups", []) + payload.get("source_groups", []),
    }


def test_missing_required_observed_fails_before_runner(tmp_path):
    chunks, observed, _ = fixture_inputs(tmp_path)
    for paths in ([], observed[:1], observed[1:]):
        with pytest.raises(ValueError, match="observed"):
            build_candidate(chunks=chunks, observed=paths, out_dir=tmp_path / "candidate",
                            runner=lambda argv: pytest.fail("runner called"))


def test_incomplete_gold150_fails_before_runner(tmp_path):
    chunks, observed, _ = fixture_inputs(tmp_path)
    observed[0].write_text("cases: [{id: one, question: one}]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="observed"):
        build_candidate(chunks=chunks, observed=observed, out_dir=tmp_path / "candidate",
                        runner=lambda argv: pytest.fail("runner called"))


def test_orchestrator_excludes_sources_and_requires_exact_quota(tmp_path):
    chunks, observed, cases = fixture_inputs(tmp_path)
    calls = []

    def fake_runner(argv):
        calls.append(argv)
        exclusions = argv_exclusions(argv)
        assert "old" in exclusions["excluded_ids"] and "D|1|1" in exclusions["excluded_groups"]
        write_result(tmp_path / "candidate", cases)
        return 0

    build_candidate(chunks=chunks, observed=observed, out_dir=tmp_path / "candidate",
                    seed=1, model="fixture", runner=fake_runner)
    assert len(calls) == 1
    assert json.loads((tmp_path / "candidate" / "generation-run.json").read_text())["usage"]["total_tokens"] == 7


def test_rejected_primary_and_group_excluded_on_retry(tmp_path):
    chunks, observed, cases = fixture_inputs(tmp_path)
    calls = []

    def fake_runner(argv):
        calls.append(argv)
        if len(calls) == 1:
            write_result(tmp_path / "candidate", cases[:-1], rejected=[{"primary_chunk_id": "rejected", "reason": "fixture"}])
            return 2
        exclusions = argv_exclusions(argv)
        assert "rejected" in exclusions["excluded_ids"] and "R|2|1" in exclusions["excluded_groups"]
        write_result(tmp_path / "candidate", cases)
        return 0

    build_candidate(chunks=chunks, observed=observed, out_dir=tmp_path / "candidate", runner=fake_runner)
    assert len(calls) == 2
    registry = json.loads((tmp_path / "candidate" / "contamination-registry.json").read_text())
    assert "rejected" in registry["citation_ids"]
    assert "R|2|1" in registry["source_groups"]
    run = json.loads((tmp_path / "candidate" / "generation-run.json").read_text())
    assert run["rejected"][0]["primary_chunk_id"] == "rejected"


@pytest.mark.parametrize("damage", ["missing_fields", "duplicate_question"])
def test_malformed_sixty_rows_cannot_get_success_receipt(tmp_path, damage):
    chunks, observed, cases = fixture_inputs(tmp_path)
    if damage == "missing_fields":
        cases[0] = {"question_type": "direct"}
    else:
        cases[0]["question"] = cases[1]["question"]

    def fake_runner(argv):
        write_result(tmp_path / "candidate", cases)
        return 0

    with pytest.raises(ValueError, match="structural"):
        build_candidate(chunks=chunks, observed=observed, out_dir=tmp_path / "candidate", runner=fake_runner)
    assert not (tmp_path / "candidate" / "generation-run.json").exists()


def test_thousands_of_exclusions_use_bounded_file_argument_and_preserve_retry_exclusions(tmp_path):
    chunks, observed, cases = fixture_inputs(tmp_path)
    extra = [{"chunk_id": f"blocked-{i}", "doc_id": f"B-{i}", "page_start": 1,
              "article_path": {"article": "9", "clause": "1"}} for i in range(4000)]
    with chunks.open("a", encoding="utf-8") as handle:
        handle.write("".join(json.dumps(row) + "\n" for row in extra))
    observed[0].write_text(yaml.safe_dump({"cases": [
        {"id": f"gold-{i}", "question": f"seen {i}", "expected_citations": [f"blocked-{i}"]}
        for i in range(4000)
    ]}), encoding="utf-8")
    calls = []

    def fake_runner(argv):
        calls.append(argv)
        assert len(" ".join(argv)) < 2000
        assert "--exclusions-json" in argv
        exclusions = argv_exclusions(argv)
        assert "blocked-3999" in exclusions["excluded_ids"]
        if len(calls) == 1:
            write_result(tmp_path / "candidate", cases[:-1], rejected=[{"primary_chunk_id": "rejected", "reason": "fixture"}])
            return 2
        assert "rejected" in exclusions["excluded_ids"]
        assert "R|2|1" in exclusions["excluded_groups"]
        write_result(tmp_path / "candidate", cases)
        return 0

    build_candidate(chunks=chunks, observed=observed, out_dir=tmp_path / "candidate", runner=fake_runner)
    assert len(calls) == 2
