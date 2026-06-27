"""Build the H1 contamination registry from previously exposed repository artifacts.

This is an inventory/novelty-control utility only.  It must not be imported by,
or used to tune, a retriever.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable

import yaml


ROOTS = ("evals", "research", "tests", "docs", "data/laws/eval")
EXCLUDED_PARTS = {".git", "__pycache__", "html", "h1"}
TEXT_SUFFIXES = {".yaml", ".yml", ".json", ".jsonl", ".csv", ".md", ".txt", ".py", ".ipynb"}
STRUCTURED_SUFFIXES = {".yaml", ".yml", ".json", ".jsonl", ".csv"}
SIGNAL_RE = re.compile(
    r"(?i)(question|query|intent(?:_id)?|câu\s*hỏi|cau\s*hoi|retrieval[_ -]?failure)"
)
EXPLICIT_ARTIFACTS = {
    "evals/gold/pilot-manifest.yaml",
    "evals/gold/pilot-review-workbook.md",
    "evals/gold/pilot-corrections.yaml",
}
MARKDOWN_QUESTION_RE = re.compile(
    r"(?im)^\s*(?:[-*]\s+|\d+[.)]\s+)?(?:question|query|câu hỏi)\s*[:：]\s*(.+?)\s*$"
)
PYTHON_QUESTION_RE = re.compile(
    r"""(?im)(?:["']?(?:question|query)["']?\s*[:=]\s*)["']([^"'\r\n]{8,})["']"""
)
QUESTION_KEYS = {
    "question",
    "query",
    "user_question",
    "normalized_question",
    "raw_question",
    "original_question",
}
ID_KEYS = ("id", "case_id", "record_id", "slot_id", "intent_id", "legacy_id")
INTENT_KEYS = ("intent_id", "intent", "intent_group_id", "reasoning_type")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_question(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).casefold()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def intent_fingerprint(node: dict[str, Any], question: str) -> dict[str, Any]:
    result = {"question_tokens": sorted(set(normalize_question(question).split()))}
    for key in ("domain", "reasoning_type", "intent_id", "intent_group_id", "answerable"):
        if key in node and isinstance(node[key], (str, int, float, bool, type(None))):
            result[key] = node[key]
    return result


def walk_records(value: Any, location: str = "$") -> Iterable[tuple[dict[str, Any], str]]:
    if isinstance(value, dict):
        yield value, location
        for key, child in value.items():
            yield from walk_records(child, f"{location}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from walk_records(child, f"{location}[{index}]")


def load_structured(path: Path) -> Any:
    suffix = path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        return yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    if suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8-sig"))
    if suffix == ".jsonl":
        return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))
    raise ValueError(f"unsupported structured suffix: {suffix}")


def record_id(node: dict[str, Any], fallback: str) -> str:
    for key in ID_KEYS:
        value = node.get(key)
        if value not in (None, ""):
            return str(value)
    return fallback


def extract_records(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if path.suffix.lower() in STRUCTURED_SUFFIXES:
        try:
            value = load_structured(path)
        except (OSError, UnicodeError, ValueError, yaml.YAMLError, json.JSONDecodeError):
            return records
        for node, location in walk_records(value):
            question_key = next(
                (key for key in QUESTION_KEYS if isinstance(node.get(key), str) and node[key].strip()),
                None,
            )
            intent_values = {
                key: node[key]
                for key in INTENT_KEYS
                if key in node and isinstance(node[key], (str, int, float, bool, type(None)))
            }
            if not question_key and not intent_values:
                continue
            question = node[question_key].strip() if question_key else ""
            records.append(
                {
                    "record_id": record_id(node, location),
                    "location": location,
                    "raw_question": question or None,
                    "normalized_question": normalize_question(question) if question else None,
                    "structured_intent_fingerprint": intent_fingerprint(node, question),
                    "exposure_status": "previously_exposed_or_potentially_used",
                    "inclusion_reason": "structured question/query/intent field",
                }
            )
        return records

    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return records
    patterns = (MARKDOWN_QUESTION_RE, PYTHON_QUESTION_RE)
    seen: set[str] = set()
    for pattern in patterns:
        for index, match in enumerate(pattern.finditer(text), start=1):
            question = match.group(1).strip()
            normalized = normalize_question(question)
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            line = text.count("\n", 0, match.start()) + 1
            records.append(
                {
                    "record_id": f"line-{line}-{index}",
                    "location": f"line:{line}",
                    "raw_question": question,
                    "normalized_question": normalized,
                    "structured_intent_fingerprint": {
                        "question_tokens": sorted(set(normalized.split()))
                    },
                    "exposure_status": "previously_exposed_or_potentially_used",
                    "inclusion_reason": "question/query text pattern in unstructured artifact",
                }
            )
    return records


def candidate_paths(repo: Path) -> Iterable[Path]:
    for root_name in ROOTS:
        root = repo / root_name
        if not root.exists():
            continue
        for path in root.rglob("*"):
            relative = path.relative_to(repo)
            if (
                path.is_file()
                and path.suffix.lower() in TEXT_SUFFIXES
                and not any(part in EXCLUDED_PARTS for part in relative.parts)
            ):
                yield path


def build(repo: Path) -> dict[str, Any]:
    artifacts = []
    for path in sorted(candidate_paths(repo), key=lambda item: item.as_posix()):
        data = path.read_bytes()
        try:
            text = data.decode("utf-8-sig")
        except UnicodeError:
            continue
        relative = path.relative_to(repo).as_posix()
        if not SIGNAL_RE.search(text) and relative not in EXPLICIT_ARTIFACTS:
            continue
        records = extract_records(path)
        artifacts.append(
            {
                "path": relative,
                "sha256": sha256_bytes(data),
                "size_bytes": len(data),
                "exposure_status": "previously_exposed_or_potentially_used",
                "inclusion_reason": "artifact contains question/query/intent or retrieval-failure signal",
                "record_count": len(records),
                "records": records,
            }
        )
    return {
        "schema_version": "1.0",
        "campaign_id": "H1-fresh-locked-holdout",
        "purpose": "novelty screening only; prohibited for retriever tuning",
        "scan_roots": list(ROOTS),
        "excluded_path_parts": sorted(EXCLUDED_PARTS),
        "artifact_count": len(artifacts),
        "record_count": sum(item["record_count"] for item in artifacts),
        "artifacts": artifacts,
    }


def report(registry: dict[str, Any], registry_sha256: str) -> str:
    rows = [
        "# H1 Contamination Inventory Report",
        "",
        "Registry này chỉ dùng để loại trùng/leakage khi tạo fresh holdout; cấm dùng để tune C1/C2.",
        "",
        f"- Registry SHA-256: `{registry_sha256}`",
        f"- Artifacts inventoried: {registry['artifact_count']}",
        f"- Extracted question/query/intent records: {registry['record_count']}",
        f"- Scan roots: `{', '.join(registry['scan_roots'])}`",
        "",
        "| Artifact | SHA-256 | Records |",
        "|---|---|---:|",
    ]
    for artifact in registry["artifacts"]:
        rows.append(
            f"| `{artifact['path']}` | `{artifact['sha256']}` | {artifact['record_count']} |"
        )
    rows.extend(
        [
            "",
            "## Interpretation",
            "",
            "- `record_count = 0` means the artifact matched a contamination signal but no safe structured or explicit question pattern was extracted.",
            "- Such artifacts remain in the inventory and must be manually considered during semantic intent review.",
            "- Re-run the builder after any pre-freeze authoring source changes; compare both artifact hashes and registry SHA-256.",
            "",
        ]
    )
    return "\n".join(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    registry = build(args.repo.resolve())
    args.out_dir.mkdir(parents=True, exist_ok=True)
    registry_bytes = (json.dumps(registry, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    registry_path = args.out_dir / "contamination-registry.json"
    registry_path.write_bytes(registry_bytes)
    digest = sha256_bytes(registry_bytes)
    (args.out_dir / "contamination-registry.sha256").write_text(
        f"{digest}  contamination-registry.json\n", encoding="utf-8"
    )
    (args.out_dir / "contamination-inventory-report.md").write_text(
        report(registry, digest), encoding="utf-8"
    )
    print(f"artifacts={registry['artifact_count']} records={registry['record_count']} sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
