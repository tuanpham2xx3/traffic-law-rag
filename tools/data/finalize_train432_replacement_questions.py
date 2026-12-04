"""Freeze a reviewed question handoff only after independent receipts verify."""
import json

from tools.data.train432_readiness_artifacts import encode, snapshot, verify_snapshot
from tools.data.verify_train432_replacement_questions_v2 import FLOW, OUT as DRAFT, REVIEWS, verify

OUT = FLOW / "03-reviewed-replacements-v1"


def verify_reviewed_handoff() -> list[str]:
    errors = verify_snapshot(OUT, {"questions.jsonl", "independent-reviews.jsonl", "STATUS.json"})
    for name, source in (("questions.jsonl", DRAFT / "questions.jsonl"), ("independent-reviews.jsonl", REVIEWS)):
        path = OUT / name
        if not path.is_file() or not source.is_file() or path.read_bytes() != source.read_bytes():
            errors.append(f"reviewed_handoff_byte_mismatch:{name}")
    if verify().get("gate") != "PASS_INDEPENDENT_REPLACEMENT_QUESTION_REVIEW":
        errors.append("question_review_not_independent_pass")
    return errors


def main() -> None:
    checked = verify()
    if checked["gate"] != "PASS_INDEPENDENT_REPLACEMENT_QUESTION_REVIEW":
        raise ValueError(json.dumps(checked, ensure_ascii=False))
    status = {"gate": "PASS_REPLACEMENT_QUESTION_REVIEW", "questions": 14, "independent_pass": 14, "holds": 0, "atomic_facts": checked["atomic_facts"], "training_authorized": False, "current_law_certified": False}
    snapshot(OUT, {"questions.jsonl": (DRAFT / "questions.jsonl").read_bytes(), "independent-reviews.jsonl": REVIEWS.read_bytes(), "STATUS.json": encode(status)}, [DRAFT / "questions.jsonl", DRAFT / "manifest.json", REVIEWS, FLOW / "02-allocation-v2/manifest.json"])
    print(json.dumps(status, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
