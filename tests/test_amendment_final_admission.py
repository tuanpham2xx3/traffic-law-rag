from tools.data.amendment_final_admission import TOKENIZER_SHA256, audit_and_admit


def authored(family="NEW::dieu_1"):
    quote = "exact quote"
    return {"id": "q", "canonical_family": family, "query": "question",
            "required_facts": [{"fact": "fact", "quote": quote}], "review_status": "codex_reviewed",
            "reviewer": "Codex", "train_admitted": False,
            "candidates": [
                {"label": "positive", "canonical_family": family, "verified": True,
                 "supported_fact_indexes": [0], "passage": quote, "reason": "supports"},
                {"label": "negative", "verified": True, "supported_fact_indexes": [], "passage": "negative a", "reason": "none"},
                {"label": "negative", "verified": True, "supported_fact_indexes": [], "passage": "negative b", "reason": "none"},
            ]}


def pair(rows):
    return {"gate": "PASS_PAIR384_VISIBILITY", "passed": True, "rows_audited": rows,
            "missing_fact_quotes": 0, "truncated_positive_quotes": 0, "tokenizer_sha256": TOKENIZER_SHA256}


def call(row=None, blocked=None, old=None):
    row = row or authored()
    return audit_and_admit(
        [{"canonical_family": row["canonical_family"]}], blocked or [], [row],
        [{"chunk_id": "c", "canonical_family": row["canonical_family"], "split": "quarantine", "train_admitted": False}],
        old or [], {"gate": "PASS_AUTHORING_REVIEW_PILOT", "rows_pass": 12, "pair384": pair(12)},
        {"gate": "PASS_AUTHORING_WAVE", "wave_rows": 26, "review_audit": {"pair384": pair(26)}},
    )


def test_promotes_only_reviewed_family_after_all_gates():
    result = call()
    assert result["gate"] == "PASS_EXPANSION_TRAIN_ADMISSION"
    assert result["promoted_family_count"] == 1
    assert result["split_rows"][0]["split"] == "train"
    assert result["train_rows"][0]["train_admitted"] is True


def test_protected_or_blocked_family_cannot_be_promoted():
    result = call(old=[{"canonical_family": "NEW::dieu_1", "split": "gold_blocked"}])
    assert result["gate"] == "STOP_NOT_MET_EXPANSION_TRAIN_ADMISSION"
    result = call(blocked=[{"canonical_family": "NEW::dieu_1"}])
    assert "authored_blocked_family_overlap" in result["issues"]


def test_invalid_negative_or_pair_gate_fails_closed():
    row = authored()
    row["candidates"][1]["supported_fact_indexes"] = [0]
    result = call(row=row)
    assert "negative_contract_invalid:q" in result["issues"]
    assert result["split_rows"][0]["split"] == "quarantine"
    assert result["promoted_chunk_count"] == 0
