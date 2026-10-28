"""Discover and snapshot an explicit road-law source expansion edition.

The tool is create-only.  It verifies the official landing page and symbol,
captures every linked official PDF, records hashes, and compares exact bytes
with existing local PDFs.  Discovery never grants train eligibility.
"""
from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import re
import time
import unicodedata
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests

from tools.eval.current_law_coverage import validate_url


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.casefold() != "a":
            return
        href = dict(attrs).get("href")
        if isinstance(href, str):
            self.links.append(href)


def visible_text(raw_html: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw_html)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html_lib.unescape(text)).strip()


def normalized_identity(value: str) -> str:
    # Some official pages contain Cyrillic lookalikes in Vietnamese symbols,
    # e.g. NĐ-CР where the final Р is U+0420 rather than Latin P.
    value = unicodedata.normalize("NFKC", value).translate(str.maketrans({
        "Р": "P", "р": "p", "С": "C", "с": "c",
    }))
    return "".join(ch for ch in value.casefold() if ch.isalnum())


def extract_pdf_links(raw_html: str, landing_url: str) -> list[str]:
    parser = _LinkParser()
    parser.feed(raw_html)
    links = []
    for href in parser.links:
        absolute = urljoin(landing_url, href)
        if not urlsplit(absolute).path.casefold().endswith(".pdf"):
            continue
        try:
            validate_url(absolute)
        except ValueError:
            continue
        links.append(absolute)
    return sorted(set(links))


def _read_official(url: str, *, timeout: float, max_bytes: int) -> tuple[bytes, str, str]:
    validate_url(url, resolve_dns=True)
    last_error: Exception | None = None
    for attempt in range(3):
        current = url
        try:
            for _ in range(6):
                with requests.get(current, headers={"User-Agent": "TrafficLegalSourceAudit/1.0"},
                                  timeout=(15, timeout), allow_redirects=False, stream=True) as response:
                    status = response.status_code
                    if status in (301, 302, 303, 307, 308):
                        current = validate_url(urljoin(current, response.headers.get("Location", "")), resolve_dns=True)
                        continue
                    if status != 200:
                        raise ValueError(f"HTTP status {status}")
                    declared = response.headers.get("Content-Length")
                    if declared and int(declared) > max_bytes:
                        raise ValueError("download exceeds byte limit")
                    parts, total = [], 0
                    for part in response.iter_content(chunk_size=1024 * 1024):
                        if not part:
                            continue
                        total += len(part)
                        if total > max_bytes:
                            raise ValueError("download exceeds byte limit")
                        parts.append(part)
                    return b"".join(parts), current, response.headers.get("Content-Type", "")
            raise ValueError("redirect limit exceeded")
        except requests.RequestException as error:
            last_error = error
            if attempt < 2:
                time.sleep(2 ** attempt)
                continue
            break
    raise ValueError(f"transport failed after retries: {type(last_error).__name__}")


def _existing_pdf_hashes(roots: list[Path]) -> dict[str, list[str]]:
    hashes: dict[str, list[str]] = {}
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*.pdf"):
            hashes.setdefault(sha256_file(path), []).append(str(path))
    return hashes


def discover(config: dict, output: Path, *, timeout: float = 30.0) -> dict:
    if output.exists():
        raise FileExistsError(f"create-only output already exists: {output}")
    sources = config.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("non-empty sources required")
    for path_key, hash_key in (("parent_gate_path", "parent_gate_sha256"),
                               ("gold_registry_path", "gold_registry_sha256")):
        pinned = Path(config[path_key])
        if not pinned.is_file() or sha256_file(pinned) != config[hash_key]:
            raise ValueError(f"pinned artifact identity mismatch: {path_key}")
    ids = [row.get("source_id") for row in sources]
    if len(ids) != len(set(ids)) or any(not isinstance(x, str) or not re.fullmatch(r"[a-z0-9-]+", x) for x in ids):
        raise ValueError("unique safe source_id required")
    existing = _existing_pdf_hashes([Path(p) for p in config.get("existing_pdf_roots", [])])
    max_pdf_bytes = config.get("max_pdf_bytes", 100_000_000)
    if not isinstance(max_pdf_bytes, int) or not 1_000_000 <= max_pdf_bytes <= 150_000_000:
        raise ValueError("max_pdf_bytes outside safe bounds")
    output.mkdir(parents=True)
    raw_root = output / "raw"
    raw_root.mkdir()
    results = []
    for source in sources:
        landing = validate_url(source["landing_url"])
        page_raw, final_landing, page_type = _read_official(landing, timeout=timeout, max_bytes=5_000_000)
        page_html = page_raw.decode("utf-8", errors="replace")
        page_text = visible_text(page_html)
        if normalized_identity(source["official_symbol"]) not in normalized_identity(page_text):
            raise ValueError(f"official symbol not found on landing page: {source['source_id']}")
        pdf_urls = extract_pdf_links(page_html, final_landing)
        if not pdf_urls:
            raise ValueError(f"no official PDF link found: {source['source_id']}")
        source_dir = raw_root / source["source_id"]
        source_dir.mkdir()
        attachments = []
        for index, pdf_url in enumerate(pdf_urls, start=1):
            raw, final_url, media_type = _read_official(pdf_url, timeout=timeout, max_bytes=max_pdf_bytes)
            if not raw.startswith(b"%PDF-"):
                raise ValueError(f"attachment is not PDF: {source['source_id']} #{index}")
            name = Path(urlsplit(final_url).path).name or f"attachment-{index}.pdf"
            if not name.casefold().endswith(".pdf"):
                name = f"attachment-{index}.pdf"
            target = source_dir / name
            with target.open("xb") as stream:
                stream.write(raw)
            digest = sha256_bytes(raw)
            attachments.append({
                "attachment_index": index,
                "url": pdf_url,
                "final_url": final_url,
                "media_type": media_type,
                "relative_path": target.relative_to(output).as_posix(),
                "byte_count": len(raw),
                "sha256": digest,
                "exact_existing_pdf_paths": sorted(existing.get(digest, [])),
                "pdf_magic_verified": True,
                "role": "main_or_appendix_unreviewed",
            })
        results.append({
            **source,
            "landing_final_url": final_landing,
            "landing_media_type": page_type,
            "landing_sha256": sha256_bytes(page_raw),
            "official_symbol_verified_on_page": True,
            "attachments": attachments,
            "review_status": "UNREVIEWED",
            "train_eligible": False,
        })
    manifest = {
        "schema": "road-law-source-discovery-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "parent_gate_path": config["parent_gate_path"],
        "parent_gate_sha256": config["parent_gate_sha256"],
        "gold_registry_path": config["gold_registry_path"],
        "gold_registry_sha256": config["gold_registry_sha256"],
        "instrument_count": len(results),
        "physical_pdf_count": sum(len(r["attachments"]) for r in results),
        "sources": results,
        "gate": "PASS_DISCOVERY_DOWNLOADED",
        "relation_audit": "PENDING",
        "train_admitted": 0,
    }
    (output / "source-ledger.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args(argv)
    config = json.loads(args.config.read_text(encoding="utf-8"))
    result = discover(config, args.output, timeout=args.timeout)
    print(json.dumps({
        "gate": result["gate"],
        "instrument_count": result["instrument_count"],
        "physical_pdf_count": result["physical_pdf_count"],
        "train_admitted": result["train_admitted"],
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
