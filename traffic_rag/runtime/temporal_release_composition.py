"""Trusted opt-in composition for the pinned bounded-demo source release."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from traffic_rag.runtime.temporal_answer_service import (
    load_reviewed_date_registry,
    load_reviewed_relation_registry,
)
from traffic_rag.runtime.temporal_runtime_adapter import TemporalRuntimeAdapter


CORPUS_SHA256 = "f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e"
DATE_REPORT_SHA256 = "42aa21fc23473747c30f6d578c4b5ab863f38ed076f608a166ce8099d02cce60"
DATE_SELECTION_SHA256 = "9086271f4a60fe4d5d048662e6d99de198e7685cfe492945eb1a35316d1be7cb"
RELATION_REPORT_SHA256 = "76d39eef99058696b6cc5fe0132e6ff1c7150262643057061764f49ab60d019f"
RELATION_SELECTION_SHA256 = "40942379d7489822f9d932f61dd8c62832b90c788184fb3e71d619f6782d09da"


def compose_temporal_release(base, *, release_root: Path | None = None):
    """Wrap once, controlled by process configuration rather than request data.

    Pin failures abort startup; disabled releases retain the original runtime.
    ``release_root`` is a trusted deploy/test parameter, never a request field.
    """
    if os.environ.get("TRAFFIC_RAG_TEMPORAL_SOURCE_RELATIVE_ENABLED", "").strip().lower() != "true":
        return base
    if isinstance(base, TemporalRuntimeAdapter):
        return base
    path = Path(base.config.chunks_path)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CORPUS_SHA256:
        raise ValueError("temporal_corpus_hash_mismatch")
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    corpus = {row["chunk_id"]: row for row in rows}
    if len(corpus) != len(rows):
        raise ValueError("temporal_duplicate_chunk_id")
    root = (Path(release_root) if release_root is not None else Path(__file__).resolve().parents[2]) / "reports/validity-current-v1"
    dates = load_reviewed_date_registry(
        corpus, root / "date-source-review/date-source-review-report.json",
        root / "date-source-review/source-selection.json",
        expected_report_sha256=DATE_REPORT_SHA256,
        expected_selection_sha256=DATE_SELECTION_SHA256,
    )
    relations = load_reviewed_relation_registry(
        corpus, root / "relation-source-review/relation-source-review-adjudicated.json",
        root / "relation-source-review/source-selection.json",
        expected_report_sha256=RELATION_REPORT_SHA256,
        expected_selection_sha256=RELATION_SELECTION_SHA256,
    )
    return TemporalRuntimeAdapter(base, corpus, reviewed_dates=dates, reviewed_relations=relations)
