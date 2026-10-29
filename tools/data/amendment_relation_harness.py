"""Offline, fail-closed harness for legal amendment relation closure.

The harness adapts existing read-only review artifacts into one diagnostic
registry. It certifies neither legal truth nor corpus admission; it reports the
next blocking obligations with exact provenance.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1"
ALLOWED_OPERATIONS = {"amends", "adds", "replaces", "repeals", "guides", "corrects", "references", "unknown"}
ALLOWED_SCOPES = {"provision", "phrase", "appendix", "whole_instrument", "effective_status", "mixed", "unknown"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def safe_path(value: str, root: Path = ROOT) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("path_missing_or_not_string")
    path = Path(value)
    if not path.is_absolute():
        path = root / path
    path = path.resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"path_outside_repository:{value}")
    return path


def input_binding(path: Path) -> dict[str, str]:
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "sha256": digest(path)}


def _edge_id(source_doc: str, source_provision: str, operation: str, target_doc: str, targets: list[str], quote_hash: str) -> str:
    identity = json.dumps([source_doc, source_provision, operation, target_doc, targets, quote_hash], ensure_ascii=False, separators=(",", ":"))
    return "rel_" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]


def _source_image_evidence(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "mode": "source_image",
        "snapshot_path": row.get("official_pdf"),
        "snapshot_sha256": row.get("official_pdf_sha256"),
        "reviewed_images": row.get("reviewed_images") or [],
    }


def adapt_current_artifacts(base: Path = BASE) -> dict[str, Any]:
    bca_path = base / "bca/relation-review-v1.json"
    bxd_path = base / "bxd/relation-ledger-v1/relations.json"
    nd_path = base / "nd/relation-evidence.json"
    body_root = base / "vietnamese-bodies-v3"
    inputs = [input_binding(path) for path in (bca_path, bxd_path, nd_path)]
    edges: list[dict[str, Any]] = []
    queue: list[dict[str, str]] = []

    bca = json.loads(bca_path.read_text(encoding="utf-8"))
    for row in bca["relations"]:
        operation = row["operation"] if row["operation"] in ALLOWED_OPERATIONS else "unknown"
        scope = "mixed" if row["operation"].startswith("mixed_") else "provision"
        targets = [row["to_provision"]]
        quote_hash = row["web_quote_sha256"]
        edge = {
            "source_doc": row["from_doc"], "source_provision": row["from_provision"],
            "source_edition": "original", "operation": operation, "scope_kind": scope,
            "operative_quote": row["operative_quote"], "operative_quote_sha256": quote_hash,
            "target_doc": row["to_doc"], "target_edition": "original", "target_provisions": targets,
            "physical_pages": row.get("physical_pages") or [], "evidence": _source_image_evidence(row),
            "reviewer": row.get("reviewer"), "review_provenance": "source_image",
            "effective_from": None, "effective_quote": None, "transition": None,
            "closure_complete": bool(row.get("temporal_closure_complete")),
            "verdict": "verified_scope" if row.get("verdict") == "operative_scope_source_verified" else "blocked",
            "block_reason": None if scope != "mixed" else "mixed operative article must be atomized",
            "admitted": bool(row.get("admitted")), "source_group": None, "split": "unassigned",
        }
        edge["edge_id"] = _edge_id(edge["source_doc"], edge["source_provision"], operation, edge["target_doc"], targets, quote_hash)
        edges.append(edge)
    queue.extend({"source": "bca/relation-review-v1.json", "item": item} for item in bca.get("remaining_queue") or [])

    nd = json.loads(nd_path.read_text(encoding="utf-8"))
    for row in nd:
        snapshot = Path(row["official_snapshot_path"])
        text_path = snapshot.with_name("official-text.txt")
        target = "điểm a khoản 6 Điều 4" if row["from_symbol"] == "ND-218-2026" else "multiple provisions in Điều 9 khoản 1"
        scope = "provision" if row["from_symbol"] == "ND-218-2026" else "phrase"
        edge = {
            "source_doc": row["from_symbol"], "source_provision": row["from_provision"],
            "source_edition": "original", "operation": "amends" if scope == "provision" else "replaces",
            "scope_kind": scope, "operative_quote": row["operative_quote"],
            "operative_quote_sha256": row["operative_quote_sha256"],
            "target_doc": row["to_symbol"], "target_edition": "original", "target_provisions": [target],
            "physical_pages": row.get("physical_pages") or [],
            "evidence": {"mode": "text_snapshot", "snapshot_path": str(snapshot),
                         "snapshot_sha256": row["official_snapshot_sha256"],
                         "text_path": str(text_path), "text_sha256": row["official_text_sha256"],
                         "text_hash_mode": "utf8_text"},
            "reviewer": row.get("reviewer"), "review_provenance": "official_source",
            "effective_from": row.get("effective_date"), "effective_quote": None, "transition": None,
            "closure_complete": bool(row.get("closure_complete")), "verdict": "verified_scope",
            "block_reason": "multi-target phrase replacement must be atomized" if scope == "phrase" else None,
            "admitted": False, "source_group": None, "split": "unassigned",
        }
        edge["edge_id"] = _edge_id(edge["source_doc"], edge["source_provision"], edge["operation"], edge["target_doc"], edge["target_provisions"], edge["operative_quote_sha256"])
        edges.append(edge)

    bxd = json.loads(bxd_path.read_text(encoding="utf-8"))
    for row in bxd["relations"]:
        binding = (row.get("source_pdf_bindings") or [{}])[0]
        quote = row.get("operative_heading") or ""
        edge = {
            "source_doc": row["from_doc"], "source_provision": row["from_provision"],
            "source_edition": "original", "operation": "unknown", "scope_kind": "unknown",
            "operative_quote": quote, "operative_quote_sha256": row.get("operative_heading_sha256") or text_digest(quote),
            "target_doc": row["target_doc"], "target_edition": "original",
            "target_provisions": row.get("target_provisions") or [], "physical_pages": row.get("physical_pages") or [],
            "evidence": {"mode": "discovery", "snapshot_path": binding.get("source_pdf"),
                         "snapshot_sha256": binding.get("source_sha256")},
            "reviewer": None, "review_provenance": "tvpl_marker_discovery",
            "effective_from": None, "effective_quote": None, "transition": None,
            "closure_complete": False, "verdict": "blocked", "block_reason": row.get("reason"),
            "admitted": False, "source_group": None, "split": "unassigned",
        }
        edge["edge_id"] = _edge_id(edge["source_doc"], edge["source_provision"], edge["operation"], edge["target_doc"], edge["target_provisions"], edge["operative_quote_sha256"])
        edges.append(edge)
    queue.extend({"source": "bxd/relation-ledger-v1/relations.json", "item": item} for item in bxd.get("remaining_queue") or [])

    markers = []
    for path in sorted(body_root.glob("*/markers.json")):
        inputs.append(input_binding(path))
        for index, marker in enumerate(json.loads(path.read_text(encoding="utf-8"))):
            if marker.get("data_type") != "amend-guidance":
                continue
            markers.append({"marker_id": f"{path.parent.name}:{index}", "doc_id": path.parent.name,
                            "anchor": marker.get("anchor"), "text": marker.get("text"),
                            "disposition": "pending", "relation_edge_ids": []})

    return {
        "schema": "legal-amendment-closure-v1", "inputs": inputs,
        "edges": edges, "markers": markers, "queue": queue,
        "gold_split_impact": {"checked": False, "registry_path": None, "registry_sha256": None},
        "coverage_complete": False, "admitted": False,
    }


def _valid_date(value: Any) -> bool:
    if not isinstance(value, str) or not DATE_RE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def audit_registry(registry: dict[str, Any], root: Path = ROOT) -> dict[str, Any]:
    integrity: list[str] = []
    if registry.get("schema") != "legal-amendment-closure-v1":
        integrity.append("unsupported_schema")
    if not registry.get("edges"):
        integrity.append("empty_relation_inventory")
    for field in ("coverage_complete", "admitted"):
        if not isinstance(registry.get(field), bool):
            integrity.append(f"{field}_must_be_boolean")

    for binding in registry.get("inputs") or []:
        try:
            path = safe_path(binding.get("path", ""), root)
            if not path.is_file():
                integrity.append(f"input_missing:{binding.get('path')}")
            elif digest(path) != binding.get("sha256"):
                integrity.append(f"input_hash_mismatch:{binding.get('path')}")
        except (OSError, ValueError) as exc:
            integrity.append(str(exc))

    results = []
    seen_ids: set[str] = set()
    target_slots: dict[tuple[str, str, str | None], list[dict[str, Any]]] = defaultdict(list)
    for edge in registry.get("edges") or []:
        issues: list[str] = []
        edge_id = edge.get("edge_id")
        if not isinstance(edge_id, str) or not edge_id:
            issues.append("missing_edge_id")
        elif edge_id in seen_ids:
            issues.append("duplicate_edge_id")
        else:
            seen_ids.add(edge_id)
        if edge.get("operation") not in ALLOWED_OPERATIONS:
            issues.append("invalid_operation")
        if edge.get("scope_kind") not in ALLOWED_SCOPES:
            issues.append("invalid_scope_kind")
        for field in ("source_doc", "source_provision", "target_doc"):
            if not isinstance(edge.get(field), str) or not edge[field].strip():
                issues.append(f"missing_{field}")
        targets = edge.get("target_provisions")
        if not isinstance(targets, list) or not targets or any(not isinstance(value, str) or not value.strip() for value in targets):
            issues.append("missing_target_provisions")
            targets = []
        if len(targets) != 1 and edge.get("scope_kind") != "whole_instrument":
            issues.append("edge_not_atomic")
        quote = edge.get("operative_quote")
        if not isinstance(quote, str) or not quote.strip():
            issues.append("missing_operative_quote")
        elif text_digest(quote) != edge.get("operative_quote_sha256"):
            issues.append("operative_quote_hash_mismatch")
        for field in ("closure_complete", "admitted"):
            if not isinstance(edge.get(field), bool):
                issues.append(f"{field}_must_be_boolean")
        if edge.get("admitted") is True:
            issues.append("admission_forbidden_in_harness")

        evidence = edge.get("evidence") or {}
        mode = evidence.get("mode")
        try:
            snapshot = safe_path(evidence.get("snapshot_path", ""), root)
            if not snapshot.is_file():
                issues.append("snapshot_missing")
            elif digest(snapshot) != evidence.get("snapshot_sha256"):
                issues.append("snapshot_hash_mismatch")
        except (OSError, ValueError):
            issues.append("snapshot_path_invalid")
        if mode == "text_snapshot":
            try:
                text_path = safe_path(evidence.get("text_path", ""), root)
                if not text_path.is_file():
                    issues.append("text_snapshot_missing")
                elif evidence.get("text_hash_mode") == "utf8_text" and text_digest(text_path.read_text(encoding="utf-8")) != evidence.get("text_sha256"):
                    issues.append("text_snapshot_hash_mismatch")
                elif evidence.get("text_hash_mode") != "utf8_text" and digest(text_path) != evidence.get("text_sha256"):
                    issues.append("text_snapshot_hash_mismatch")
                elif isinstance(quote, str) and " ".join(quote.split()) not in " ".join(text_path.read_text(encoding="utf-8").split()):
                    issues.append("operative_quote_not_in_text_snapshot")
            except (OSError, ValueError, UnicodeError):
                issues.append("text_snapshot_invalid")
        elif mode == "pdf_text":
            try:
                packet_path = safe_path(evidence.get("page_text_path", ""), root)
                if digest(packet_path) != evidence.get("page_text_sha256"):
                    issues.append("page_text_hash_mismatch")
                else:
                    pages = json.loads(packet_path.read_text(encoding="utf-8"))
                    selected = edge.get("physical_pages") or []
                    if not selected:
                        issues.append("physical_pages_unbound")
                    elif any(type(p) is not int or p < 1 or p > evidence.get("page_count",0) for p in selected):
                        issues.append("physical_page_out_of_bounds")
                    visible = ' '.join(p['text'] for p in pages if p['physical_page'] in selected)
                    if isinstance(quote,str) and ' '.join(quote.split()) not in ' '.join(visible.split()):
                        issues.append("operative_quote_not_in_selected_pages")
            except (OSError,ValueError,KeyError,TypeError):
                issues.append("page_text_packet_invalid")
        elif mode == "source_image":
            images = evidence.get("reviewed_images")
            if not isinstance(images, list) or not images:
                issues.append("reviewed_images_missing")
            for image in images or []:
                try:
                    image_path = safe_path(image.get("path", ""), root)
                    if not image_path.is_file() or digest(image_path) != image.get("sha256"):
                        issues.append("reviewed_image_hash_mismatch")
                except (OSError, ValueError):
                    issues.append("reviewed_image_invalid")
        elif mode != "discovery":
            issues.append("invalid_evidence_mode")

        if edge.get("verdict") == "verified_scope":
            if mode == "discovery":
                issues.append("verified_from_discovery_only")
            if not edge.get("reviewer"):
                issues.append("verified_without_reviewer")
        elif edge.get("verdict") != "blocked":
            issues.append("invalid_verdict")
        if edge.get("verdict") == "blocked" and not edge.get("block_reason"):
            issues.append("blocked_without_reason")
        if edge.get("operation") == "unknown" or edge.get("scope_kind") in {"unknown", "mixed"}:
            issues.append("operation_or_scope_not_atomized")
        plain_payload = (edge.get('payload_shape') == 'plain_text'
                         and edge.get('payload_verified') is True
                         and mode == 'text_snapshot'
                         and edge.get('verdict') == 'verified_scope')
        if edge.get("scope_kind") == "appendix" and edge.get("operation") != "repeals" and edge.get("table_verified") is not True and not plain_payload:
            issues.append("appendix_table_not_verified")
        if edge.get("effective_from") is not None and not _valid_date(edge.get("effective_from")):
            issues.append("invalid_effective_date")
        if edge.get("closure_complete") is True and edge.get("operation") not in {"guides", "references"}:
            if edge.get("target_canonical_verified") is not True:
                issues.append("target_canonical_not_verified")
            if not edge.get("effective_from") or not edge.get("effective_quote"):
                issues.append("closure_missing_effective_evidence")
            elif mode == "text_snapshot":
                try:
                    temporal_text = safe_path(evidence.get("text_path", ""), root).read_text(encoding="utf-8")
                    if " ".join(edge["effective_quote"].split()) not in " ".join(temporal_text.split()):
                        issues.append("effective_quote_not_in_text_snapshot")
                except (OSError, ValueError):
                    issues.append("effective_quote_source_unavailable")
        if edge.get("transition") is not None:
            transition = edge["transition"]
            if not isinstance(transition, dict) or not transition.get("quote") or not transition.get("condition"):
                issues.append("invalid_transition")
        if not edge.get("source_group") or edge.get("split") in (None, "unassigned"):
            issues.append("gold_split_impact_unresolved")

        for target in targets:
            target_slots[(str(edge.get("target_doc")), target, edge.get("effective_from"))].append(edge)
        blocking = bool(issues) or edge.get("verdict") != "verified_scope" or edge.get("closure_complete") is not True
        results.append({"edge_id": edge_id, "source_doc": edge.get("source_doc"), "target_doc": edge.get("target_doc"),
                        "operation": edge.get("operation"), "status": "blocked" if blocking else "pass", "issues": sorted(set(issues))})

    clear_overlap_ids=set()
    overlap_review=registry.get('overlap_review')
    if overlap_review:
        try:
            review_path=safe_path(overlap_review.get('path',''),root)
            if digest(review_path)!=overlap_review.get('sha256'):
                integrity.append('overlap_review_hash_mismatch')
            else:
                edge_map={e['edge_id']:e for e in registry.get('edges') or []}
                for group in json.loads(review_path.read_text(encoding='utf-8')):
                    if group.get('clear_coarse_overlap_flag') is not True:continue
                    sources=group.get('operative_sources') or []
                    if not sources or any(s.get('edge_id') not in edge_map or
                        edge_map[s['edge_id']]['operative_quote_sha256']!=s.get('operative_quote_sha256') for s in sources):
                        integrity.append('overlap_review_quote_revision_mismatch');continue
                    clear_overlap_ids.update(s['edge_id'] for s in sources)
        except (OSError,ValueError,TypeError):
            integrity.append('overlap_review_invalid')
    for slot, edges in target_slots.items():
        signatures = {(edge.get("operation"), edge.get("operative_quote_sha256")) for edge in edges}
        if len(signatures) > 1 and slot[2] is not None:
            ids = {edge.get("edge_id") for edge in edges}
            for result in results:
                if result["edge_id"] in ids and result['edge_id'] not in clear_overlap_ids:
                    result["issues"] = sorted(set(result["issues"] + ["same_target_time_conflict_requires_review"]))
                    result["status"] = "blocked"

    marker_results = []
    known_edges = {result["edge_id"] for result in results}
    for marker in registry.get("markers") or []:
        issues = []
        disposition = marker.get("disposition")
        if disposition not in {"verified", "rejected", "duplicate", "blocked", "pending"}:
            issues.append("invalid_marker_disposition")
        linked = marker.get("relation_edge_ids")
        if not isinstance(linked, list) or any(edge_id not in known_edges for edge_id in linked):
            issues.append("invalid_marker_edge_link")
        if disposition in {"pending", "blocked"}:
            issues.append("marker_unresolved")
        if disposition == "verified" and not linked:
            issues.append("verified_marker_without_edge")
        if disposition in {"rejected", "duplicate"} and not marker.get("reason"):
            issues.append("marker_disposition_without_reason")
        marker_results.append({"marker_id": marker.get("marker_id"), "doc_id": marker.get("doc_id"),
                               "status": "blocked" if issues else "pass", "issues": issues})

    queue = registry.get("queue") or []
    if not isinstance(queue, list):
        integrity.append("queue_must_be_list")
        queue = []
    gold = registry.get("gold_split_impact") or {}
    gold_checked = gold.get("checked") is True
    if gold_checked:
        try:
            gold_path = safe_path(gold.get("registry_path", ""), root)
            gold_checked = gold_path.is_file() and digest(gold_path) == gold.get("registry_sha256")
        except (OSError, ValueError):
            gold_checked = False
    scans = registry.get("instrument_scans") or []
    scans_complete = bool(scans) and all(
        isinstance(scan, dict) and all(scan.get(field) is True for field in
            ("incoming_complete", "outgoing_complete", "temporal_complete", "edition_verified"))
        and bool(scan.get("evidence_paths")) for scan in scans)
    counts = Counter(result["status"] for result in results)
    issue_counts = Counter(issue for result in results for issue in result["issues"])
    marker_counts = Counter(result["status"] for result in marker_results)
    verdict_counts = Counter(str(edge.get("verdict")) for edge in registry.get("edges") or [])
    operation_counts = Counter(str(edge.get("operation")) for edge in registry.get("edges") or [])
    if integrity:
        gate = "STOP_NOT_MET_DATA_INTEGRITY"
    elif registry.get("source_internal_reference_conflicts"):
        gate = "STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT"
    elif queue or counts["blocked"] or marker_counts["blocked"] or not scans_complete:
        gate = "STOP_NOT_MET_RELATION_CLOSURE"
    elif not gold_checked:
        gate = "STOP_NOT_MET_GOLD_SPLIT_IMPACT"
    else:
        gate = "PASS_AMENDMENT_CLOSURE"
    return {
        "schema": "legal-amendment-harness-report-v1", "gate": gate,
        "inputs": len(registry.get("inputs") or []), "edges_total": len(results),
        "edges_pass": counts["pass"], "edges_blocked": counts["blocked"],
        "edges_verified_scope": verdict_counts["verified_scope"],
        "edges_discovery_blocked": verdict_counts["blocked"],
        "operation_counts": dict(sorted(operation_counts.items())),
        "markers_total": len(marker_results), "markers_blocked": marker_counts["blocked"],
        "queue_remaining": len(queue), "gold_split_checked": gold_checked,
        "instrument_scans_complete": scans_complete,
        "source_internal_reference_conflicts": len(registry.get("source_internal_reference_conflicts") or []),
        "integrity_errors": sorted(set(integrity)), "edge_issue_counts": dict(sorted(issue_counts.items())),
        "edge_results": results, "marker_results": marker_results,
    }


def write_report(registry: dict[str, Any], report: dict[str, Any], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=False)
    (output / "normalized-registry.json").write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "edge-results.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in report["edge_results"]), encoding="utf-8")
    (output / "marker-results.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in report["marker_results"]), encoding="utf-8")
    (output / "queue.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in registry.get("queue") or []), encoding="utf-8")
    summary = {key: value for key, value in report.items() if key not in {"edge_results", "marker_results"}}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    rows = "".join(f"<tr><td>{html.escape(str(row['edge_id']))}</td><td>{html.escape(str(row['source_doc']))}</td><td>{html.escape(str(row['operation']))}</td><td>{html.escape(str(row['target_doc']))}</td><td>{html.escape(', '.join(row['issues']) or 'PASS')}</td></tr>" for row in report["edge_results"])
    page = f"""<!doctype html><meta charset='utf-8'><title>Amendment relation closure</title>
<style>body{{font:15px system-ui;margin:24px;color:#173438}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccd;padding:8px;vertical-align:top}}code{{background:#eef;padding:2px 5px}}</style>
<h1>Amendment relation closure</h1><p>Gate: <code>{html.escape(report['gate'])}</code></p>
<p>{report['edges_verified_scope']} edges have source/scope verification, but {report['edges_pass']}/{report['edges_total']} pass full closure; {report['markers_blocked']}/{report['markers_total']} markers unresolved; queue {report['queue_remaining']}.</p>
<table><tr><th>Edge</th><th>Source</th><th>Operation</th><th>Target</th><th>Issues</th></tr>{rows}</table>"""
    (output / "review.html").write_text(page, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    registry = adapt_current_artifacts()
    report = audit_registry(registry)
    write_report(registry, report, args.output)
    print(json.dumps({key: value for key, value in report.items() if key not in {"edge_results", "marker_results"}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
