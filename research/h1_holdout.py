"""Deterministic, fail-closed validation helpers for the H1 sealed holdout.

Semantic similarity is intentionally not computed here.  H1 must supply
precomputed semantic evidence; missing or malformed evidence is a hard failure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml


REASONING_QUOTA = {
    "single_hop": 10,
    "multi_hop": 6,
    "temporal": 5,
    "adversarial": 5,
    "refusal": 4,
}
HARD_SCORE = 0.92
HARD_JACCARD = 0.85
LEXICAL_REVIEW = 0.75
SEMANTIC_HARD = 0.90
SEMANTIC_REVIEW = 0.82
REQUIRED_FINGERPRINT_FIELDS = {
    "user_goal",
    "legal_issue",
    "actor",
    "action_object",
    "conditions_exceptions",
    "time",
    "requested_outcome",
    "gold_source",
}


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    case_id: str | None = None
    severity: str = "critical"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_data(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    return json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)


def cases_from(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("cases", "records", "entries"):
            if isinstance(data.get(key), list):
                return data[key]
    raise ValueError("dataset must be a list or contain cases/records/entries")


def evidence_by_case(data: Any) -> dict[str, dict[str, Any]]:
    records = cases_from(data)
    return {
        str(record.get("case_id") or record.get("id")): record
        for record in records
        if record.get("case_id") or record.get("id")
    }


def normalize_question(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("đ", "d")
    text = re.sub(r"(?<=\d)[.,](?=\d)", "", text)
    text = re.sub(r"\bđiều\s+(\d+)\b", r"dieu \1", text)
    text = re.sub(r"\b(km\s*/?\s*h|kmh)\b", "km/h", text)
    text = re.sub(r"[^\w/]+", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def canonical_question_hash(text: str) -> str:
    return hashlib.sha256(normalize_question(text).encode("utf-8")).hexdigest()


def _ngrams(text: str, n: int = 3) -> Counter[str]:
    padded = f"  {text}  "
    return Counter(padded[index : index + n] for index in range(len(padded) - n + 1))


def _cosine(left: Counter[str], right: Counter[str]) -> float:
    dot = sum(value * right.get(key, 0) for key, value in left.items())
    left_norm = sum(value * value for value in left.values()) ** 0.5
    right_norm = sum(value * value for value in right.values()) ** 0.5
    score = dot / (left_norm * right_norm) if left_norm and right_norm else 0.0
    return min(1.0, max(0.0, score))


def lexical_scores(left: str, right: str) -> dict[str, float]:
    left_norm, right_norm = normalize_question(left), normalize_question(right)
    left_tokens, right_tokens = set(left_norm.split()), set(right_norm.split())
    union = left_tokens | right_tokens
    return {
        "token_jaccard": len(left_tokens & right_tokens) / len(union) if union else 1.0,
        "character_ngram_cosine": _cosine(_ngrams(left_norm), _ngrams(right_norm)),
        "sequence_similarity": SequenceMatcher(None, left_norm, right_norm).ratio(),
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _pair_key(left_id: str, right_id: str) -> tuple[str, str]:
    return tuple(sorted((left_id, right_id)))


def _resolved_pairs(record: Mapping[str, Any]) -> dict[tuple[str, str], Mapping[str, Any]]:
    output = {}
    for item in record.get("lexical_collision_reviews", []) or []:
        other = str(item.get("other_case_id", ""))
        case_id = str(record.get("case_id") or record.get("id") or "")
        if other and case_id:
            output[_pair_key(case_id, other)] = item
    return output


def validate_novelty(
    fresh_cases: list[Mapping[str, Any]],
    historical_cases: list[Mapping[str, Any]],
    evidence: Mapping[str, Mapping[str, Any]],
) -> list[Issue]:
    issues: list[Issue] = []
    fresh_ids: set[str] = set()
    fresh_intents: set[str] = set()
    historical_ids = {str(case.get("id")) for case in historical_cases}
    historical_intents = {str(case.get("intent_id")) for case in historical_cases}
    historical_hashes = {
        canonical_question_hash(str(case.get("question", ""))): str(case.get("id"))
        for case in historical_cases
    }

    for case in fresh_cases:
        case_id = str(case.get("id", ""))
        intent_id = str(case.get("intent_id", ""))
        question_hash = canonical_question_hash(str(case.get("question", "")))
        if not case_id or case_id in fresh_ids or case_id in historical_ids:
            issues.append(Issue("duplicate_id", "ID is missing or already used", case_id or None))
        if not intent_id or intent_id in fresh_intents or intent_id in historical_intents:
            issues.append(Issue("duplicate_intent_id", "Intent ID is missing or already used", case_id))
        if question_hash in historical_hashes:
            issues.append(
                Issue("normalized_exact_duplicate", f"Matches {historical_hashes[question_hash]}", case_id)
            )
        fresh_ids.add(case_id)
        fresh_intents.add(intent_id)

    all_cases = [(case, True) for case in fresh_cases] + [
        (case, False) for case in historical_cases
    ]
    resolved: dict[tuple[str, str], Mapping[str, Any]] = {}
    for record in evidence.values():
        resolved.update(_resolved_pairs(record))
    for index, (left, left_is_fresh) in enumerate(all_cases):
        for right, right_is_fresh in all_cases[index + 1 :]:
            if not (left_is_fresh or right_is_fresh) or (not left_is_fresh and right_is_fresh):
                continue
            left_id, right_id = str(left.get("id")), str(right.get("id"))
            scores = lexical_scores(str(left.get("question", "")), str(right.get("question", "")))
            if max(scores.values()) >= HARD_SCORE or scores["token_jaccard"] >= HARD_JACCARD:
                issues.append(
                    Issue(
                        "lexical_hard_duplicate",
                        f"{left_id} vs {right_id}: {scores}",
                        left_id if left_is_fresh else right_id,
                    )
                )
            elif max(scores.values()) >= LEXICAL_REVIEW:
                review = resolved.get(_pair_key(left_id, right_id))
                if not review or review.get("verdict") != "distinct":
                    issues.append(
                        Issue(
                            "unresolved_lexical_review",
                            f"{left_id} vs {right_id}: {scores}",
                            left_id if left_is_fresh else right_id,
                        )
                    )

    for case in fresh_cases:
        case_id = str(case.get("id", ""))
        record = evidence.get(case_id)
        if not record:
            issues.append(Issue("missing_novelty_evidence", "No novelty evidence", case_id))
            continue
        score = record.get("semantic_score")
        if not isinstance(score, (int, float)) or not 0 <= score <= 1:
            issues.append(Issue("missing_semantic_score", "Valid precomputed score required", case_id))
            continue
        if not record.get("nearest_historical_case_id"):
            issues.append(Issue("missing_nearest_historical_case", "Nearest historical case required", case_id))
        fingerprint = record.get("fingerprint_comparison")
        if not isinstance(fingerprint, Mapping) or not REQUIRED_FINGERPRINT_FIELDS <= set(fingerprint):
            issues.append(Issue("missing_fingerprint_comparison", "Complete structured fingerprint required", case_id))
        if score >= SEMANTIC_HARD:
            issues.append(Issue("semantic_hard_duplicate", f"Semantic score {score} >= {SEMANTIC_HARD}", case_id))
        reviewers = record.get("semantic_reviewers", []) or []
        distinct_reviewers = {
            review.get("reviewer")
            for review in reviewers
            if review.get("verdict") == "distinct" and review.get("reviewer")
        }
        if SEMANTIC_REVIEW <= score < SEMANTIC_HARD and len(distinct_reviewers) < 2:
            issues.append(Issue("insufficient_semantic_review", "Two independent distinct verdicts required", case_id))
        if record.get("structured_intent_verdict") != "distinct":
            issues.append(Issue("structured_intent_not_distinct", "Structured intent verdict must be distinct", case_id))
        if record.get("a5a_verdict") not in {"distinct_candidate", "passed"}:
            issues.append(Issue("a5a_not_passed", "A5a verdict missing or not passed", case_id))
        if record.get("a5b_verdict") not in {"distinct_candidate", "passed"}:
            issues.append(Issue("a5b_not_passed", "A5b verdict missing or not passed", case_id))
    return issues


def validate_reviews(
    cases: list[Mapping[str, Any]],
    review_log: Any,
    gold_owner: str = "user",
) -> list[Issue]:
    issues: list[Issue] = []
    records = cases_from(review_log)
    by_case: dict[str, list[Mapping[str, Any]]] = {}
    for record in records:
        by_case.setdefault(str(record.get("case_id", "")), []).append(record)
    role_aliases = {
        "adversarial": {"adversarial", "devils_advocate", "A3"},
        "source": {"source", "source_verifier", "A4"},
        "human": {"human", "human_approver", "gold_owner"},
    }
    for case in cases:
        case_id = str(case.get("id", ""))
        version = case.get("case_version", 1)
        checksum = case.get("draft_checksum") or case.get("checksum")
        records = by_case.get(case_id, [])
        selected: dict[str, Mapping[str, Any]] = {}
        for canonical_role, aliases in role_aliases.items():
            matches = [record for record in records if record.get("role") in aliases]
            if not matches:
                issues.append(Issue(f"missing_{canonical_role}_review", "Required review absent", case_id))
                continue
            selected[canonical_role] = matches[-1]
            record = matches[-1]
            expected = "approved" if canonical_role == "human" else "passed"
            if record.get("verdict") != expected:
                issues.append(Issue(f"{canonical_role}_not_passed", f"Expected {expected}", case_id))
            if record.get("case_version") != version or record.get("checksum") != checksum:
                issues.append(Issue("stale_review", f"{canonical_role} review does not match case version/checksum", case_id))
        author = case.get("author") or (case.get("source_provenance") or {}).get("author")
        if "source" in selected and selected["source"].get("reviewer") == author:
            issues.append(Issue("separation_of_duties", "Author source-verified own case", case_id))
        if "adversarial" in selected and selected["adversarial"].get("reviewer") == author:
            issues.append(Issue("separation_of_duties", "Author adversarially reviewed own case", case_id))
        if "human" in selected and selected["human"].get("reviewer") != gold_owner:
            issues.append(Issue("invalid_gold_owner", "Only configured Gold Owner may approve", case_id))
        open_severe = [
            issue
            for record in records
            for issue in record.get("issues", []) or []
            if issue.get("severity") in {"critical", "high"} and issue.get("status", "open") != "resolved"
        ]
        if open_severe:
            issues.append(Issue("open_critical_high_issue", f"{len(open_severe)} open issue(s)", case_id))
    return issues


def validate_dataset_shape(cases: list[Mapping[str, Any]]) -> list[Issue]:
    issues: list[Issue] = []
    if len(cases) != 30:
        issues.append(Issue("entry_count", f"Expected 30, found {len(cases)}"))
    if len({case.get("intent_id") for case in cases}) != 30:
        issues.append(Issue("intent_count", "Expected 30 unique intents"))
    counts = Counter(case.get("reasoning_type") for case in cases)
    if dict(counts) != REASONING_QUOTA:
        issues.append(Issue("reasoning_quota", f"Expected {REASONING_QUOTA}, found {dict(counts)}"))
    for case in cases:
        case_id = str(case.get("id", ""))
        if case.get("split") != "test":
            issues.append(Issue("invalid_split", "H1 case must use test split", case_id))
        if not case.get("as_of_date"):
            issues.append(Issue("missing_as_of_date", "Pinned as_of_date required", case_id))
    return issues


def validate_manifest(manifest: Mapping[str, Any], root: Path) -> list[Issue]:
    issues: list[Issue] = []
    if manifest.get("entries") != 30 or manifest.get("unique_intents") != 30:
        issues.append(Issue("manifest_counts", "Manifest must declare 30 entries and intents"))
    if manifest.get("status") != "frozen":
        issues.append(Issue("manifest_status", "Manifest status must be frozen"))
    if manifest.get("max_runs") != 1:
        issues.append(Issue("manifest_max_runs", "Manifest max_runs must be 1"))
    hashes = manifest.get("artifact_hashes")
    if not isinstance(hashes, Mapping) or not hashes:
        return issues + [Issue("missing_artifact_hashes", "Non-empty artifact_hashes required")]
    for relative_path, expected_hash in hashes.items():
        path = root / relative_path
        if not path.is_file():
            issues.append(Issue("missing_manifest_artifact", str(path)))
        elif not re.fullmatch(r"[0-9a-f]{64}", str(expected_hash)):
            issues.append(Issue("invalid_sha256", str(relative_path)))
        elif sha256_file(path) != expected_hash:
            issues.append(Issue("hash_mismatch", str(relative_path)))
    return issues


def build_report(
    fresh_cases: list[Mapping[str, Any]],
    historical_cases: list[Mapping[str, Any]],
    novelty_evidence: Mapping[str, Mapping[str, Any]],
    review_log: Any,
    manifest: Mapping[str, Any] | None = None,
    manifest_root: Path | None = None,
) -> dict[str, Any]:
    issues = validate_dataset_shape(fresh_cases)
    issues += validate_novelty(fresh_cases, historical_cases, novelty_evidence)
    issues += validate_reviews(fresh_cases, review_log)
    if manifest is not None:
        issues += validate_manifest(manifest, manifest_root or Path("."))
    return {
        "verdict": "failed" if issues else "passed",
        "entry_count": len(fresh_cases),
        "intent_count": len({case.get("intent_id") for case in fresh_cases}),
        "issue_count": len(issues),
        "issues": [issue.to_dict() for issue in issues],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--historical", type=Path, nargs="+", required=True)
    parser.add_argument("--novelty", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    fresh = cases_from(load_data(args.dataset))
    historical = [case for path in args.historical for case in cases_from(load_data(path))]
    report = build_report(
        fresh,
        historical,
        evidence_by_case(load_data(args.novelty)),
        load_data(args.reviews),
        load_data(args.manifest) if args.manifest else None,
        args.manifest.parent if args.manifest else None,
    )
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    print(rendered)
    if args.report:
        args.report.write_text(rendered, encoding="utf-8")
    return int(report["verdict"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
