import json
from pathlib import Path

from traffic_eval.gates.rf11_4_legal_enumeration_benchmark_gate import DECISION_NO_IMPROVEMENT, DECISION_PASS, build_report


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_rf11_4_passes_clean_metrics(tmp_path: Path) -> None:
    packs = tmp_path / "packs.jsonl"
    audits = tmp_path / "audit.json"
    _write_jsonl(
        packs,
        [
            {
                "intent": "enumerate_violations",
                "required_legal_units": ["D::dieu_1::khoan_1::diem_a"],
                "expanded_legal_units": ["D::dieu_1::khoan_1", "D::dieu_1::khoan_1::diem_a"],
            }
        ],
    )
    audits.write_text(json.dumps({"rows": [{"audit": {"passed": True, "invented_citations": [], "missing_required_units": []}}]}), encoding="utf-8")

    report = build_report(pack_results=packs, audit_report_path=audits, out_dir=tmp_path / "out")

    assert report["decision"] == DECISION_PASS
    assert report["metrics"]["invented_citation_count"] == 0


def test_rf11_4_records_no_improvement_for_invented_citations(tmp_path: Path) -> None:
    packs = tmp_path / "packs.jsonl"
    audits = tmp_path / "audit.json"
    _write_jsonl(packs, [{"intent": "enumerate_violations", "required_legal_units": ["U"], "expanded_legal_units": ["U"]}])
    audits.write_text(json.dumps({"rows": [{"audit": {"passed": False, "invented_citations": ["BAD"], "missing_required_units": []}}]}), encoding="utf-8")

    report = build_report(pack_results=packs, audit_report_path=audits, out_dir=tmp_path / "out")

    assert report["decision"] == DECISION_NO_IMPROVEMENT
    assert "invented_citation_count" in report["failures"]
