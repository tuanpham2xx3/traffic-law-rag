import json

import traffic_eval.gates.bm25_validity_answer_hygiene_gate as gate
from traffic_eval.gates.bm25_validity_answer_hygiene_gate import RAW_QUERY_SENTINEL, main, response_surface_leaks
from traffic_rag.runtime.retriever import RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE


def test_bm25_validity_answer_hygiene_gate_writes_artifacts(tmp_path):
    out_dir = tmp_path / "answer-hygiene"

    assert main(["--out-dir", str(out_dir)]) == 0

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == "candidate_answer_hygiene_pass"
    assert report["answer_hygiene_decision"] == "candidate_answer_hygiene_pass"
    assert report["pass_criteria"]["source_pass_rate"] == 1.0
    assert report["pass_criteria"]["internal_term_leak_count"] == 0
    assert report["pass_criteria"]["citation_outside_context_count"] == 0
    assert report["pass_criteria"]["empty_answer_citation_count"] == 0
    assert report["pass_criteria"]["temporal_missing_validity_count"] == 0
    assert report["pass_criteria"]["unsafe_provider_output_cached_count"] == 0
    assert report["checks"]["exact_citation_happy_path_passes"] is True
    assert report["checks"]["validity_happy_path_passes"] is True
    assert report["checks"]["light_scenario_happy_path_passes"] is True
    assert report["checks"]["deterministic_path_passes"] is True
    assert report["checks"]["fallback_refusal_controlled"] is True
    assert report["checks"]["dirty_provider_cases_fail_closed"] is True
    assert report["checks"]["verified_answer_cached"] is True
    assert report["checks"]["manifest_switch_cache_miss"] is True
    assert report["scope"]["production_default_changed"] is False
    assert (out_dir / "runs.jsonl").exists()
    assert (out_dir / "summary.md").exists()
    assert (out_dir / "decision.md").exists()


def test_bm25_validity_answer_hygiene_artifacts_are_redacted(tmp_path):
    out_dir = tmp_path / "answer-hygiene"

    assert main(["--out-dir", str(out_dir)]) == 0

    combined = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.glob("*") if path.is_file())
    assert "RAW_QUERY_SHOULD_NOT_LEAK" not in combined
    assert "GEMINI_API_KEY=dirty-secret" not in combined
    assert '"prompt"' not in combined


def test_bm25_validity_answer_hygiene_runs_for_location_locked_candidate(tmp_path):
    out_dir = tmp_path / "answer-hygiene-location-locked"

    assert main(["--out-dir", str(out_dir), "--candidate-variant", RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "--ci"]) == 0

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == "candidate_answer_hygiene_pass"
    assert report["scope"]["forced_gate_retriever"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    assert report["checks"]["candidate_route_forced_in_gate"] is True
    assert report["checks"]["candidate_success_rows_use_candidate_variant"] is True


def test_bm25_validity_answer_hygiene_detector_flags_response_surface_leaks():
    leaks = response_surface_leaks({"ok": True, "answer": f"The BM25 chunk leaked {RAW_QUERY_SENTINEL}"})

    assert RAW_QUERY_SENTINEL.casefold() in leaks
    assert "bm25" in leaks
    assert "chunk" in leaks


def test_bm25_validity_answer_hygiene_detector_ignores_private_metadata():
    leaks = response_surface_leaks({"ok": True, "answer": "Nguon hop le.", "meta": {"raw_query": RAW_QUERY_SENTINEL}})

    assert leaks == []


def test_bm25_validity_answer_hygiene_ci_flag_controls_blocked_exit(monkeypatch, tmp_path):
    def blocked_report(args):
        return {
            "campaign": "bm25_validity_answer_hygiene_gate",
            "decision": "candidate_answer_hygiene_blocked",
            "answer_hygiene_decision": "candidate_answer_hygiene_blocked",
            "pass_criteria": {
                "source_pass_rate": 0.0,
                "internal_term_leak_count": 1,
                "citation_outside_context_count": 0,
                "empty_answer_citation_count": 0,
                "temporal_missing_validity_count": 0,
                "unsafe_provider_output_cached_count": 0,
            },
            "checks": {"forced_block": False, "raw_query_not_in_artifacts": True},
            "rows": [],
            "scope": {"production_default_changed": False},
        }

    monkeypatch.setattr(gate, "run_gate", blocked_report)

    assert main(["--out-dir", str(tmp_path / "local")]) == 0
    assert main(["--out-dir", str(tmp_path / "ci"), "--ci"]) == 1
