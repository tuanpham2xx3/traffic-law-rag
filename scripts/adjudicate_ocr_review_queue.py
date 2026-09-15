"""Adjudicate pending OCR micro-patches with Gemini via local 9Router.

This is deliberately a review-sidecar workflow.  It imports human decisions
from the browser review UI, uses them as examples for Gemini, and writes a new
candidate document tree.  It never changes workspace_v2/documents or the
production corpus in place.
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import hashlib
import json
import re
import sqlite3
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PAGE_MARKER = re.compile(r"<!--\s*tc_page:\s*(?P<page>\d+)\s+method:\s*(?P<method>[^>]+?)\s*-->")
HIGH_TYPES = {"number_or_unit", "legal_marker", "mojibake"}
AUTO_ACCEPT_CONFIDENCE = 0.985


def load_html_data(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    match = re.search(r'<script type="application/json" id="review-data">(.*?)</script>', text, re.S)
    if not match:
        raise ValueError(f"missing embedded review data: {path}")
    return json.loads(match.group(1))


def load_browser_decisions(path: Path) -> dict[str, dict[str, Any]]:
    """Read the Chromium LocalStorage value exported by the one-time extractor."""

    raw = path.read_bytes()
    if raw.startswith(b"\x01"):
        raw = raw[1:]
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("browser decisions must be a JSON object")
    return {str(key): row for key, row in value.items() if isinstance(row, dict)}


def active_router_key(sqlite_path: Path) -> str:
    """Read only the active local router key; never serialize or print it."""

    connection = sqlite3.connect(sqlite_path)
    try:
        row = connection.execute(
            "SELECT key FROM apiKeys WHERE isActive = 1 ORDER BY createdAt DESC LIMIT 1"
        ).fetchone()
    finally:
        connection.close()
    if not row or not row[0]:
        raise RuntimeError("9Router has no active local API key")
    return str(row[0])


def request_json(*, base_url: str, api_key: str, payload: dict[str, Any], timeout: int = 180) -> dict[str, Any]:
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"9Router HTTP {exc.code}") from exc
    if not isinstance(result, dict):
        raise RuntimeError("9Router returned non-object JSON")
    return result


def parse_content(response: dict[str, Any]) -> dict[str, Any]:
    try:
        content = str(response["choices"][0]["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("9Router response lacks assistant content") from exc
    if content.startswith("```"):
        lines = content.splitlines()[1:]
        if lines and lines[-1].strip() == "```":
            lines.pop()
        content = "\n".join(lines).strip()
    value = json.loads(content)
    if not isinstance(value, dict) or not isinstance(value.get("decisions"), list):
        raise RuntimeError("Gemini response does not match adjudication schema")
    return value


def human_examples(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Keep a compact, balanced sample of user decisions in every batch."""

    selected: list[dict[str, Any]] = []
    # Negative examples matter most because they tell Gemini not to invent a
    # digit/serial correction merely because it looks plausible.
    selected.extend(row for row in rows if row.get("decision") == "rejected")
    seen: set[tuple[str, str]] = set()
    for row in rows:
        pair = (str(row.get("type")), str(row.get("decision")))
        if pair in seen or row.get("decision") != "accepted":
            continue
        seen.add(pair)
        selected.append(row)
    return [
        {
            "decision": str(row.get("decision")),
            "type": str(row.get("type")),
            "ocr": str(row.get("original")),
            "accepted_patch": str(row.get("suggestion")),
        }
        for row in selected[:12]
    ]


def prompt_for_batch(items: list[dict[str, Any]], examples: list[dict[str, str]]) -> str:
    compact = []
    for row in items:
        compact.append(
            {
                "id": row["id"],
                "doc_id": row["doc_id"],
                "page": row["page"],
                "type": row["type"],
                "risk": row["risk"],
                "ocr": row["original"],
                "proposed_patch": row["suggestion"],
                "context": row["context"],
            }
        )
    schema = {
        "decisions": [
            {
                "id": "same id",
                "decision": "accept|reject|defer",
                "confidence": 0.0,
                "reason": "short Vietnamese reason",
            }
        ]
    }
    return (
        "Bạn là reviewer OCR tiếng Việt cực kỳ thận trọng cho văn bản pháp luật. "
        "Chỉ đánh giá patch đã đề xuất, không tạo patch mới, không viết lại câu và không suy đoán số/Điều/khoản. "
        "accept chỉ khi OCR hiện tại sai rõ ràng từ ngữ cảnh. reject khi OCR hiện tại hợp lý hoặc patch suy đoán. "
        "defer khi không đủ bằng chứng. Với number_or_unit, legal_marker, mojibake: mặc định defer trừ khi bằng chứng rất rõ. "
        "Xóa (proposed_patch rỗng) chỉ accept khi chuỗi là rác/bố cục không mang nghĩa pháp lý. "
        "Ví dụ quyết định người dùng là tham chiếu bắt buộc nhưng không suy rộng mù quáng:\n"
        + json.dumps(examples, ensure_ascii=False)
        + "\nTrả đúng một JSON, không markdown. SCHEMA="
        + json.dumps(schema, ensure_ascii=False)
        + "\nITEMS="
        + json.dumps(compact, ensure_ascii=False)
    )


def adjudicate_batch(
    items: list[dict[str, Any]], *, base_url: str, api_key: str, model: str, examples: list[dict[str, str]]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    response: dict[str, Any] = {}
    parsed: dict[str, Any] | None = None
    error = ""
    # Router/provider occasionally returns prose despite the contract. Retry
    # once with JSON mode; a persistent failure becomes a safe defer, not a
    # failed corpus run.
    for attempt in range(2):
        try:
            response = request_json(
                base_url=base_url,
                api_key=api_key,
                payload={
                    "model": model,
                    "temperature": 0,
                    "stream": False,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt_for_batch(items, examples)
                            + ("\nLượt trước sai schema. Chỉ trả JSON object đúng schema." if attempt else ""),
                        }
                    ],
                },
            )
            parsed = parse_content(response)
            break
        except Exception as exc:  # a failed micro-batch is safely deferred
            error = f"{type(exc).__name__}: {exc}"
    if parsed is None:
        return (
            [
                {
                    **item,
                    "decision": "defer",
                    "confidence": 0.0,
                    "reason": f"router_batch_failure:{error[:180]}",
                    "model": str(response.get("model") or ""),
                    "usage": response.get("usage") or {},
                }
                for item in items
            ],
            response.get("usage") or {},
        )
    expected = {item["id"] for item in items}
    decisions: dict[str, dict[str, Any]] = {}
    for raw in parsed["decisions"]:
        if not isinstance(raw, dict) or str(raw.get("id")) not in expected:
            continue
        decision = str(raw.get("decision") or "defer")
        if decision not in {"accept", "reject", "defer"}:
            decision = "defer"
        try:
            confidence = max(0.0, min(1.0, float(raw.get("confidence"))))
        except (TypeError, ValueError):
            confidence = 0.0
        decisions[str(raw["id"])] = {
            "decision": decision,
            "confidence": confidence,
            "reason": str(raw.get("reason") or ""),
        }
    rows = []
    for item in items:
        verdict = decisions.get(item["id"], {"decision": "defer", "confidence": 0.0, "reason": "missing_model_decision"})
        rows.append({**item, **verdict, "model": str(response.get("model") or ""), "usage": response.get("usage") or {}})
    return rows, response.get("usage") or {}


def replace_once(text: str, original: str, suggestion: str) -> tuple[str, bool]:
    if not original:
        return text, False
    index = text.find(original)
    if index < 0:
        return text, False
    return text[:index] + suggestion + text[index + len(original) :], True


def eligible_for_apply(row: dict[str, Any]) -> bool:
    """Translate the user-approved examples into bounded apply rules.

    High-risk legal/numeric fields still need image/manual evidence.  For the
    remaining types, formatting/word-boundary fixes are materially safer and
    Gemini has reviewed the exact page context, so a lower but type-specific
    threshold is appropriate.
    """

    if row.get("manual") is True:
        return row.get("decision") == "accepted"
    if row.get("force_apply") is True:
        return row.get("decision") == "accept"
    if row.get("decision") != "accept" or str(row.get("risk")) == "high":
        return False
    confidence = float(row.get("confidence") or 0.0)
    issue_type = str(row.get("type") or "")
    suggestion = str(row.get("suggestion") or "")
    if issue_type == "word_break":
        return confidence >= 0.90 and bool(suggestion)
    if issue_type in {"layout_loss", "strange_character"}:
        return confidence >= 0.95 and bool(suggestion)
    if issue_type == "garbage_token":
        if suggestion:
            return confidence >= 0.95
        # Deletion has the highest semantic risk. Permit only a tiny token at
        # near-certainty; larger/word-like deletions remain in the ledger.
        return confidence >= 0.99 and len(str(row.get("original") or "")) <= 12
    return confidence >= AUTO_ACCEPT_CONFIDENCE and bool(suggestion)


def apply_to_documents(
    *,
    reviewed_root: Path,
    output_root: Path,
    manual: list[dict[str, Any]],
    auto: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Copy reviewed docs and apply only explicit, small accepted patches."""

    # The candidate tree must remain a complete corpus. Files with no queued
    # issue are still part of the corpus and must not disappear merely because
    # there is nothing to patch in them.
    for input_path in reviewed_root.rglob("*.md"):
        destination = output_root / input_path.relative_to(reviewed_root)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(input_path.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")

    by_source: dict[str, list[dict[str, Any]]] = {}
    for row in manual + auto:
        by_source.setdefault(str(row["source_md"]), []).append(row)
    ledger: list[dict[str, Any]] = []
    for source, rows in by_source.items():
        source_path = Path(source.replace("\\", "/"))
        destination = output_root / source_path.parent.name / source_path.name
        input_path = reviewed_root / source_path.parent.name / source_path.name
        text = input_path.read_text(encoding="utf-8")
        markers = list(PAGE_MARKER.finditer(text))
        pieces: list[str] = []
        cursor = 0
        by_page: dict[int, list[dict[str, Any]]] = {}
        for row in rows:
            by_page.setdefault(int(row["page"]), []).append(row)
        for number, marker in enumerate(markers):
            pieces.append(text[cursor : marker.end()])
            next_start = markers[number + 1].start() if number + 1 < len(markers) else len(text)
            body = text[marker.end() : next_start]
            for row in sorted(by_page.get(int(marker.group("page")), []), key=lambda item: int(item.get("issue_index", 0))):
                should_apply = eligible_for_apply(row)
                # A model does not get authority to make a remaining high-risk
                # legal/numeric edit from text context alone.
                if not should_apply:
                    ledger.append({**row, "apply_status": "not_applied"})
                    continue
                replacement, located = replace_once(body, str(row.get("original") or ""), str(row.get("suggestion") or ""))
                if located:
                    body = replacement
                    ledger.append({**row, "apply_status": "applied"})
                else:
                    ledger.append({**row, "apply_status": "original_not_found"})
            pieces.append(body)
            cursor = next_start
        pieces.append(text[cursor:])
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text("".join(pieces), encoding="utf-8", newline="\n")
    return ledger


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, default=Path("data/laws/workspace_v2/review/final_9router/ocr-review.html"))
    parser.add_argument("--browser-raw", type=Path, default=Path("data/laws/workspace_v2/review/final_9router/_browser_decisions_raw.bin"))
    parser.add_argument("--reviewed-root", type=Path, default=Path("data/laws/workspace_v2/review/final_9router/documents"))
    parser.add_argument("--out", type=Path, default=Path("data/laws/workspace_v2/review/final_9router/auto_adjudication_20260916"))
    parser.add_argument("--router-db", type=Path, default=Path(r"C:\Users\phamt\AppData\Roaming\9router\db\data.sqlite"))
    parser.add_argument("--base-url", default="http://127.0.0.1:20128/v1")
    parser.add_argument("--model", default="ag/gemini-3.1-pro-low")
    parser.add_argument("--batch-size", type=int, default=12)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=0, help="Limit pending rows (smoke test only).")
    args = parser.parse_args()

    payload = load_html_data(args.html)
    browser = load_browser_decisions(args.browser_raw)
    by_id = {str(row["id"]): row for row in payload["issues"]}
    human = [{**by_id[key], **value, "manual": True} for key, value in browser.items() if key in by_id]
    pending = [row for row in payload["issues"] if row["id"] not in browser]
    if args.limit > 0:
        pending = pending[: args.limit]
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "manual_decisions.json").write_text(json.dumps(human, ensure_ascii=False, indent=2), encoding="utf-8")

    api_key = active_router_key(args.router_db)
    examples = human_examples(human)
    batches = [pending[index : index + args.batch_size] for index in range(0, len(pending), args.batch_size)]
    all_rows: list[dict[str, Any]] = []
    usage = Counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [
            pool.submit(adjudicate_batch, batch, base_url=args.base_url, api_key=api_key, model=args.model, examples=examples)
            for batch in batches
        ]
        for future in concurrent.futures.as_completed(futures):
            rows, batch_usage = future.result()
            all_rows.extend(rows)
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                usage[key] += int(batch_usage.get(key) or 0)
    all_rows.sort(key=lambda row: (row["source_md"], int(row["page"]), int(row.get("issue_index", 0))))
    (args.out / "gemini_adjudications.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in all_rows), encoding="utf-8"
    )
    manual_accepted = [row for row in human if row.get("decision") == "accepted"]
    ledger = apply_to_documents(
        reviewed_root=args.reviewed_root,
        output_root=args.out / "documents",
        manual=manual_accepted,
        auto=all_rows,
    )
    (args.out / "application_ledger.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in ledger), encoding="utf-8"
    )
    applied = Counter(row["apply_status"] for row in ledger)
    decisions = Counter(row.get("decision") for row in all_rows)
    summary = {
        "schema_version": "ocr-auto-adjudication-v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": args.model,
        "manual_decisions": Counter(row.get("decision") for row in human),
        "pending_submitted_to_gemini": len(pending),
        "gemini_decisions": decisions,
        "application": applied,
        "usage": dict(usage),
        "source_modified": False,
        "production_modified": False,
    }
    (args.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=dict), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, default=dict))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
