"""Persist source/page-bound review of BCA target provisions; no promotions."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/unified37-train-ready-controller-v1/bca-target-provision-review-v3"
AUDIT = ROOT / "reports/unified37-train-ready-controller-v1/bca-target-quote-audit-v2"
REVIEW_V1 = ROOT / "reports/unified37-train-ready-controller-v1/bca-target-provision-review-v1"
BUILDER_V1 = REVIEW_V1 / "build_review.py"
SOURCES = ROOT / "data/laws/unified37/v1/sources.jsonl"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def enc(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def line(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build() -> dict[str, bytes]:
    spec = importlib.util.spec_from_file_location("bca_target_provision_review_v1", BUILDER_V1)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    prior_review, inherited_inputs = module.prepare()
    current = {r["edge_id"]: r for r in rows(AUDIT / "target-bindings.jsonl")}
    source_index = {r["instrument_id"]: r for r in rows(SOURCES)}
    rendered_path = OUT / "rendered-pages.json"
    rendered = load(rendered_path)
    rendered_index = {
        (r["document"], r["pdf_part_local_page"]): r for r in rendered["pages"]
    }
    output = []
    inputs = dict(inherited_inputs)
    inputs["reports/unified37-train-ready-controller-v1/bca-target-quote-audit-v2/manifest.json"] = sha((AUDIT / "manifest.json").read_bytes())
    inputs["reports/unified37-train-ready-controller-v1/bca-target-quote-audit-v2/target-bindings.jsonl"] = sha((AUDIT / "target-bindings.jsonl").read_bytes())
    inputs["reports/unified37-train-ready-controller-v1/bca-target-quote-audit-dispositions-v1.json"] = sha((AUDIT.parent / "bca-target-quote-audit-dispositions-v1.json").read_bytes())
    inputs["reports/unified37-train-ready-controller-v1/bca-target-provision-review-v2/manifest.json"] = sha((REVIEW_V1.parent / "bca-target-provision-review-v2/manifest.json").read_bytes())
    inputs["reports/unified37-train-ready-controller-v1/bca-target-provision-review-dispositions-v1.json"] = sha((REVIEW_V1.parent / "bca-target-provision-review-dispositions-v1.json").read_bytes())
    inputs[rendered_path.relative_to(ROOT).as_posix()] = sha(rendered_path.read_bytes())

    for old in prior_review:
        edge_id = old["edge_id"]
        now = current[edge_id]
        assert (old["operation"], old["target_doc"], old["target_provisions"]) == (now["operation"], now["target_doc"], now["target_provisions"])
        source = source_index[now["target_doc"]]
        source_pdf = source["pdf_bindings"][0]
        page_sets = [e["physical_pages_from_selected_markdown"] for e in old["evidence"]]
        pages = sorted({p for group in page_sets for p in group})
        is_appendix = str(now["target_provisions"][0]).startswith("Phụ lục")
        page_evidence = []
        for page in pages:
            reviewed_page = rendered_index.get((now["target_doc"], page))
            image = ROOT / reviewed_page["render_path"] if reviewed_page else None
            if image is not None and image.exists():
                image_hash = sha(image.read_bytes())
                if image_hash != reviewed_page["render_sha256"]:
                    raise ValueError(f"render hash mismatch: {image}")
                inputs[image.relative_to(ROOT).as_posix()] = image_hash
                visually_checked = reviewed_page["visual_verdict"] == "PASS_TARGET_CONTEXT"
                page_evidence.append({"pdf_part_local_page": page, "render_path": image.relative_to(ROOT).as_posix(), "sha256": image_hash, "visually_checked": visually_checked, "visual_note": reviewed_page.get("visual_note")})
            else:
                page_evidence.append({"pdf_part_local_page": page, "render_path": None, "sha256": None, "visually_checked": False})
        visual_complete = bool(pages) and all(x["visually_checked"] for x in page_evidence)
        if is_appendix:
            disposition = "BOUND_ORIGINAL_APPENDIX_ID_ONLY_PAYLOAD_QUARANTINED"
            target_scope_status = "APPENDIX_ID_FROM_RELATION_MARKER_ONLY_ORIGINAL_PDF_PAYLOAD_NOT_VISUALLY_REVIEWED"
            payload_verified = False
        elif "ABSENT_ADDED_" in old["status"]:
            disposition = "ADDITION_ABSENT_FROM_SELECTED_ORIGINAL_ONLY_LATER_EDITION_PENDING"
            target_scope_status = "ABSENCE_BOUND_TO_COMPLETE_ORIGINAL_PARENT_AND_ADJACENT_BOUNDARY"
            payload_verified = False
        else:
            disposition = "ORIGINAL_TARGET_PROVISION_LOCATOR_BOUND_LATER_EDITION_PENDING"
            target_scope_status = "EXACT_ARTICLE_CLAUSE_SCOPE_BOUND_TO_SELECTED_ORIGINAL"
            payload_verified = False
        output.append({
            "edge_id": edge_id,
            "source_doc": now["source_doc"],
            "source_provision": now["source_provision"],
            "operation": now["operation"],
            "target_doc": now["target_doc"],
            "target_provisions": now["target_provisions"],
            "current_target_audit_status": now["status"],
            "original_target_scope_status": target_scope_status,
            "disposition": disposition,
            "selected_original_markdown_sha256": source["markdown_sha256"],
            "selected_original_pdf_sha256": source_pdf["sha256"],
            "selected_original_pdf_path": source_pdf["path"],
            "selected_original_pdf_page_count": source_pdf["page_count"],
            "source_page_coordinate_system": source_pdf["page_coordinate_system"],
            "target_pages": page_evidence,
            "pdf_visual_review_complete_for_scoped_article": visual_complete if not is_appendix else False,
            "replacement_payload_verified": payload_verified,
            "target_edition_fully_reconciled": False,
            "relation_closure_complete": False,
            "split_issued": False,
            "train_admitted": False,
            "reviewer": "Codex /root",
            "provider_calls": 0,
        })

    assert len(output) == 20
    counts = {}
    for row in output:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
    summary = {
        "schema": "unified37-bca-target-provision-review-v3",
        "as_of": "2026-11-02",
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "target_rows_reviewed": len(output),
        "disposition_counts": counts,
        "pdf_visual_reviewed_article_rows": sum(r["pdf_visual_review_complete_for_scoped_article"] for r in output),
        "appendix_payloads_verified": sum(r["replacement_payload_verified"] for r in output),
        "target_edition_fully_reconciled": False,
        "relation_closure_complete": False,
        "train_admitted": 0,
        "limitations": [
            "A target locator in the selected original does not prove the complete later amended edition or current legal effect.",
            "Added provisions are proven absent only from the complete selected original parent/adjacent boundary, not all later editions.",
            "Four replacement appendix IDs are bound from relation markers only; original PDF payload and replacement table/form fidelity remain quarantined.",
        ],
    }
    return {
        "target-provision-review.jsonl": b"".join(line(row) for row in output),
        "inputs.json": enc({"inputs": inputs}),
        "summary.json": enc(summary),
    }


def main() -> None:
    if any((OUT / name).exists() for name in ("manifest.json", "inputs.json", "summary.json", "target-provision-review.jsonl")):
        raise SystemExit("REFUSE_OVERWRITE_CREATE_NEW_REVISION")
    outputs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in outputs.items():
        (OUT / name).write_bytes(data)
    manifest = {"schema": "unified37-bca-target-provision-review-manifest-v3", "builder_sha256": sha(Path(__file__).read_bytes()), "outputs": {name: sha(data) for name, data in outputs.items()}}
    (OUT / "manifest.json").write_bytes(enc(manifest))
    print(json.dumps(load(OUT / "summary.json"), ensure_ascii=False))


if __name__ == "__main__":
    main()
