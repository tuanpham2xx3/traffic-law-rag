"""Pinned baseline and immutable primary-source snapshots; never infers current law."""
from __future__ import annotations

import argparse
import hashlib
import html
import ipaddress
import json
import re
import socket
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit, parse_qsl
from urllib.request import HTTPRedirectHandler, Request, build_opener

CORPUS_SHA = "f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e"
ALIASES = {"LAW-TTATGTDB-2024-P1": "LAW-TTATGTDB-2024", "LAW-TTATGTDB-2024-P2": "LAW-TTATGTDB-2024", "TT-13-2025-BCA-P1": "TT-13-2025-BCA", "TT-13-2025-BCA-P2": "TT-13-2025-BCA"}
# These authorities were observed on official portals; no wildcard gov.vn trust.
OFFICIAL_HOSTS = ("vbpl.vn", "vbpl.moj.gov.vn", "vanban.chinhphu.vn", "congbao.chinhphu.vn", "congbaocdn.chinhphu.vn", "cdnchinhphu.vn", "datafiles.chinhphu.vn", "chinhphu.vn", "mof.gov.vn", "bocongan.gov.vn", "mt.gov.vn", "moc.gov.vn", "quochoi.vn", "vr.org.vn")
SOURCE_ROLES = {"properties", "history", "related", "diagram", "original", "gazette", "issuer", "search"}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, data) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def build_inventory(chunks: list[dict], cutoff: str) -> list[dict]:
    date.fromisoformat(cutoff)
    grouped = defaultdict(list)
    for chunk in chunks:
        doc = chunk["doc_id"]
        grouped[ALIASES.get(doc, doc)].append(chunk)
    rows = []
    for canonical, members in sorted(grouped.items()):
        symbols = {c.get("official_symbol") for c in members if c.get("official_symbol")}
        if len(symbols) != 1:
            raise ValueError(f"symbol disagreement for {canonical}")
        physical_ids = sorted({c["doc_id"] for c in members})
        anchored_ids = {c["doc_id"] for c in members if c.get("official_symbol")}
        unanchored_ids = set(physical_ids) - anchored_ids
        if unanchored_ids and not (
            canonical in {"LAW-TTATGTDB-2024", "TT-13-2025-BCA"}
            and all(ALIASES.get(doc) == canonical for doc in physical_ids)
            and len(physical_ids) == 2
        ):
            raise ValueError(f"physical document missing symbol anchor for {canonical}")
        rows.append({"canonical_legal_id": canonical, "physical_doc_ids": sorted({c["doc_id"] for c in members}),
                     "official_symbol": next(iter(symbols)), "title": members[0].get("title"),
                     "missing_symbol_chunk_count": sum(not c.get("official_symbol") for c in members),
                     "symbol_inheritance_scope": "identity_only_not_legal_validity",
                     "unanchored_physical_doc_ids": sorted(unanchored_ids),
                     "chunk_count": len(members), "document_role": "consolidation" if canonical == "08-VBHN-BTC-2023" else "legal_instrument",
                     "coverage_cutoff": cutoff, "coverage_certificate": None,
                     "current_applicability": "unknown", "gate": "STOP_NOT_MET_SOURCE_COVERAGE",
                     "unresolved": ["official_identity", "start_and_exceptions", "incoming_history", "outgoing_relations", "independent_review"]})
    return rows


def initialize(corpus: Path, candidate: Path, rebuilt: Path, pins: dict, output: Path, cutoff: str) -> dict:
    if digest(corpus) != CORPUS_SHA:
        raise ValueError("corpus hash differs from locked baseline")
    artifacts = pins.get("artifacts", [])
    required = {"candidate", "gold", "benchmark_source_provided", "benchmark_query_only", "runtime_code", "review_report"}
    if not required.issubset({a.get("role") for a in artifacts}):
        raise ValueError("baseline artifact roles incomplete")
    verified = []
    for artifact in artifacts:
        path = Path(artifact["path"])
        actual = digest(path)
        if actual != artifact["sha256"]:
            raise ValueError(f"artifact hash mismatch: {artifact['role']}")
        verified.append({**artifact, "verified_sha256": actual})
    pinned_candidates = [a for a in verified if a["role"] == "candidate"]
    if len(pinned_candidates) != 1 or digest(candidate) != pinned_candidates[0]["sha256"] or digest(rebuilt) != digest(candidate):
        raise ValueError("candidate rebuild differs from pinned candidate")
    chunks = [json.loads(line) for line in corpus.read_text(encoding="utf-8").splitlines() if line.strip()]
    inventory = build_inventory(chunks, cutoff)
    if len(chunks) != 5612 or len(inventory) != 18 or sum(len(r["physical_doc_ids"]) for r in inventory) != 20:
        raise ValueError("locked corpus identity counts mismatch")
    output.mkdir(parents=True, exist_ok=False)
    manifest = {"schema": "current-law-baseline-v1", "created_at": utc_now(), "cutoff": cutoff,
                "source_corpus_sha256": CORPUS_SHA, "candidate_sha256": digest(candidate),
                "rebuilt_candidate_sha256": digest(rebuilt), "rebuild_byte_identical": True,
                "chunk_count": len(chunks), "canonical_identity_count": len(inventory), "physical_doc_count": 20,
                "artifact_pins": verified, "gate": "PASS_G0_ARTIFACT_REPRODUCIBILITY",
                "focused_test_gate": "NOT_RUN_BY_THIS_TOOL", "current_law_certified": False}
    write_json(output / "baseline-manifest.json", manifest)
    with (output / "document-inventory.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
        for row in inventory:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    return manifest


def validate_url(url: str, *, resolve_dns: bool = False) -> str:
    parsed = urlsplit(url)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("only unauthenticated primary HTTPS URLs permitted")
    if not any(hostname == h or hostname.endswith("." + h) for h in OFFICIAL_HOSTS):
        raise ValueError("nonofficial host rejected")
    if any(re.search(r"(?:token|key|password|secret|authorization|credential)", key, re.I) for key, _ in parse_qsl(parsed.query)):
        raise ValueError("credential query rejected")
    if "\\" in url or any(ord(c) < 32 for c in url):
        raise ValueError("invalid URL characters")
    if resolve_dns:
        addresses = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
            raise ValueError("nonpublic DNS address rejected")
    return url


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _fetch(url: str, timeout: float):
    validate_url(url, resolve_dns=True)
    try:
        return build_opener(NoRedirect()).open(Request(url, headers={"User-Agent": "TrafficLegalSourceAudit/1.0"}), timeout=timeout)
    except HTTPError as error:
        return error


def assess_source_content(raw: bytes, media_type: str, url: str, role: str) -> dict:
    """HTTP success is transport evidence, never evidence of a document or history."""
    if raw.startswith(b"%PDF-"):
        return {"source_content_status": "PDF_BYTES_UNREVIEWED", "content_issues": []}
    text = raw[:500_000].decode("utf-8", errors="replace")
    lower = text.casefold()
    is_html = "html" in media_type.casefold() or "<html" in lower or "<!doctype html" in lower
    issues = []
    requested_pdf = urlsplit(url).path.casefold().endswith(".pdf")
    if requested_pdf and is_html:
        issues.append("PDF_URL_RETURNED_HTML")
    if is_html and ("đang tải dữ liệu" in lower or "loading data" in lower or ('id="root"' in lower and "<script" in lower)):
        issues.append("SPA_OR_LOADING_PLACEHOLDER")
    if is_html and role in {"history", "related", "properties", "diagram"}:
        issues.append("DOCUMENT_SPECIFIC_CONTENT_REQUIRES_REVIEW")
    if role == "original" and is_html:
        issues.append("ORIGINAL_SOURCE_HTML_NOT_PDF")
    if not raw:
        issues.append("EMPTY_BODY")
    return {"source_content_status": "SOURCE_CONTENT_UNVERIFIED", "content_issues": issues}


def snapshot_sources(entries: list[dict], output: Path, *, fetch=_fetch, timeout: float = 20, max_bytes: int = 20_000_000) -> dict:
    if len(entries) > 150 or not 0 < timeout <= 60 or not 0 < max_bytes <= 50_000_000:
        raise ValueError("snapshot bounds exceeded")
    ids = [e.get("source_id") for e in entries]
    if len(set(ids)) != len(ids) or any(not isinstance(x, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", x) for x in ids):
        raise ValueError("unique safe source IDs required")
    output.mkdir(parents=True, exist_ok=False)
    (output / "raw").mkdir()
    results = []
    for entry in entries:
        row = {k: entry.get(k) for k in ("source_id", "canonical_legal_id", "url", "role")}
        row.update(retrieved_at=utc_now(), final_url=None, status=None, media_type=None, sha256=None,
                   archive_path=None, error=None, redirects=[], review_status="UNREVIEWED", current_law_certified=False)
        try:
            if not isinstance(entry.get("canonical_legal_id"), str) or not entry["canonical_legal_id"] or entry.get("role") not in SOURCE_ROLES:
                raise ValueError("source identity/role invalid")
            targets = entry.get("candidate_target_ids", [])
            if not isinstance(targets, list) or any(not isinstance(t, str) or not t for t in targets):
                raise ValueError("candidate target identities invalid")
            row["candidate_target_ids"] = targets
            row["target_mapping_review_status"] = "UNREVIEWED"
            try:
                url = validate_url(entry["url"])
            except ValueError:
                row["url"] = "REDACTED_INVALID_URL"
                raise
            for attempt in range(6):
                response = fetch(url, timeout)
                try:
                    row.update(status=response.status, final_url=url, media_type=response.headers.get("Content-Type", ""))
                    if response.status in (301, 302, 303, 307, 308):
                        target = validate_url(urljoin(url, response.headers.get("Location", "")))
                        row["redirects"].append({"from": url, "to": target, "status": response.status})
                        url = target
                        continue
                    if response.status != 200:
                        raise ValueError(f"HTTP status {response.status}")
                    raw = response.read(max_bytes + 1)
                    if len(raw) > max_bytes:
                        raise ValueError("snapshot size exceeds limit")
                    row["sha256"] = hashlib.sha256(raw).hexdigest()
                    row["byte_count"] = len(raw)
                    row.update(assess_source_content(raw, row["media_type"], url, entry["role"]))
                    row["archive_path"] = f"raw/{entry['source_id']}.bin"
                    with (output / row["archive_path"]).open("xb") as stream:
                        stream.write(raw)
                    break
                finally:
                    response.close()
            else:
                raise ValueError("redirect limit exceeded")
        except Exception as error:
            # Never copy exception URL/body, which could contain reflected credentials.
            row["error"] = str(error) if isinstance(error, ValueError) else type(error).__name__
            if row["error"] in {"credential query rejected", "only unauthenticated primary HTTPS URLs permitted"}:
                row["url"] = "REDACTED_INVALID_URL"
        results.append(row)
    by_hash = defaultdict(list)
    for row in results:
        if row.get("sha256"):
            by_hash[row["sha256"]].append(row["source_id"])
    for row in results:
        row["identical_payload_source_ids"] = by_hash.get(row.get("sha256"), [])
    manifest = {"schema": "official-source-snapshots-v1", "retrieved_at": utc_now(), "sources": results,
                "gate": "STOP_NOT_MET_SOURCE_COVERAGE", "current_law_certified": False}
    write_json(output / "source-snapshots-manifest.json", manifest)
    return manifest


def certificate_gate(document: dict, sources: list[dict]) -> str:
    """G1 collection cannot authorize legal closure; G2/G3 certificates require review."""
    # This artifact collector deliberately has no authority to admit certificates.
    # An arbitrary coverage_complete flag or model-written certificate is ignored.
    return "STOP_NOT_MET_SOURCE_COVERAGE"


def merge_manifests(paths: list[Path], output: Path) -> dict:
    """Retain source identity and unreviewed target suggestions, verifying raw bytes."""
    sources, ids, inputs = [], set(), []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema") != "official-source-snapshots-v1":
            raise ValueError("unsupported snapshot manifest")
        inputs.append({"path": str(path), "sha256": digest(path)})
        for original in data["sources"]:
            row = dict(original)
            if row["source_id"] in ids:
                raise ValueError("duplicate source ID across manifests")
            ids.add(row["source_id"])
            if row.get("sha256"):
                archive = (path.parent / row["archive_path"]).resolve()
                if not archive.is_relative_to(path.parent.resolve()) or digest(archive) != row["sha256"]:
                    raise ValueError("snapshot archive path/hash mismatch")
                row.update(assess_source_content(archive.read_bytes(), row.get("media_type", ""), row.get("final_url") or row["url"], row["role"]))
                row["archive_path"] = str(archive)
            row["origin_manifest"] = str(path)
            row["review_status"] = "UNREVIEWED"
            row["current_law_certified"] = False
            sources.append(row)
    hashes = defaultdict(list)
    for row in sources:
        if row.get("sha256"):
            hashes[row["sha256"]].append(row["source_id"])
    for row in sources:
        row["identical_payload_source_ids"] = hashes.get(row.get("sha256"), [])
    result = {"schema": "official-source-snapshots-v1", "retrieved_at": utc_now(), "input_manifests": inputs,
              "sources": sources, "gate": "STOP_NOT_MET_SOURCE_COVERAGE", "current_law_certified": False}
    write_json(output, result)
    return result


def render_html(inventory: list[dict], snapshots: dict) -> str:
    esc = lambda value: html.escape(str(value), quote=True)
    sections = []
    for document in inventory:
        links = []
        for source in snapshots.get("sources", []):
            if source.get("canonical_legal_id") != document["canonical_legal_id"] and document["canonical_legal_id"] not in source.get("candidate_target_ids", []):
                continue
            try:
                url = validate_url(source["url"])
                link = f'<a target="_blank" rel="noopener noreferrer" href="{esc(url)}">{esc(source.get("role"))}</a>'
            except (ValueError, KeyError):
                link = "Invalid source URL"
            links.append(f'<li>{link}: source {esc(source.get("canonical_legal_id"))}; target mapping UNREVIEWED; HTTP {esc(source.get("status"))}; {esc(source.get("error") or "UNREVIEWED")}; content {esc(source.get("source_content_status", "SOURCE_CONTENT_UNVERIFIED"))}; {esc(", ".join(source.get("content_issues", [])))}; SHA {esc(source.get("sha256"))}</li>')
        sections.append(f'<section><h2>{esc(document["canonical_legal_id"])}</h2><p>{esc(document.get("official_symbol"))}</p><p>Files: {esc(", ".join(document.get("physical_doc_ids", [])))}</p><p class="pending">{certificate_gate(document, snapshots.get("sources", []))}</p><p>Missing: {esc(", ".join(document.get("unresolved", [])))}</p><ul>{"".join(links)}</ul></section>')
    return '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Current-law coverage review</title><style>body{font-family:system-ui;max-width:1100px;margin:24px auto;padding:16px;background:#f6f8fa}section{background:white;border:1px solid #ddd;border-radius:8px;padding:20px;margin:16px 0;overflow-wrap:anywhere}.pending{color:#995400}li{margin:12px 0}</style><h1>Official-source coverage review</h1><p>Snapshots require source and history review before current-law closure.</p>' + ''.join(sections) + '</html>'


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    init = subs.add_parser("init")
    for name in ("corpus", "candidate", "rebuilt-candidate", "pins", "output"):
        init.add_argument("--" + name, required=True, type=Path)
    init.add_argument("--cutoff", default="2026-10-13")
    snap = subs.add_parser("snapshot")
    snap.add_argument("--input", required=True, type=Path)
    snap.add_argument("--output", required=True, type=Path)
    snap.add_argument("--timeout", type=float, default=20)
    merge = subs.add_parser("merge-manifests")
    merge.add_argument("--inputs", nargs="+", required=True, type=Path)
    merge.add_argument("--output", required=True, type=Path)
    render = subs.add_parser("render")
    for name in ("inventory", "snapshots", "output"):
        render.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args(argv)
    if args.command == "init":
        result = initialize(args.corpus, args.candidate, args.rebuilt_candidate, json.loads(args.pins.read_text(encoding="utf-8")), args.output, args.cutoff)
    elif args.command == "snapshot":
        result = snapshot_sources(json.loads(args.input.read_text(encoding="utf-8"))["entries"], args.output, timeout=args.timeout)
    elif args.command == "merge-manifests":
        result = merge_manifests(args.inputs, args.output)
    else:
        inventory = [json.loads(line) for line in args.inventory.read_text(encoding="utf-8").splitlines() if line.strip()]
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(render_html(inventory, json.loads(args.snapshots.read_text(encoding="utf-8"))))
        result = {"output": str(args.output), "gate": "STOP_NOT_MET_SOURCE_COVERAGE"}
    if args.command == "snapshot":
        report = {"source_count": len(result["sources"]), "errors": sum(bool(s["error"]) for s in result["sources"]), "gate": result["gate"]}
    elif args.command == "merge-manifests":
        report = {"source_count": len(result["sources"]), "input_manifests": len(result["input_manifests"]), "gate": result["gate"]}
    elif args.command == "render":
        report = result
    else:
        report = result
    print(json.dumps(report, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
