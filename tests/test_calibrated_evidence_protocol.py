"""Neutral fixtures exercise validation, leakage gates, and mixed assertion strata."""

import copy
import hashlib
import importlib.util
import json

import pytest


MODULE = "tools.eval.calibrated_evidence_protocol"
PIN = "0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21"


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def case_and_label(index=0, split="calibration", status="supported"):
    text = f"Neutral source {split} {index}."
    draft = f"Neutral assertion {split} {index}."
    case = {
        "id": f"{split}-{index}", "split": split,
        "family": f"{split}-family-{index}",
        "template_group": f"{split}-template-{index}",
        "raw_question": f"Neutral question {split} {index}?",
        "context": [{"id": "t1", "role": "user", "text": "Neutral prior user context."}],
        "draft": draft, "actual_citations": ["s1"],
        "original_sources": [{"chunk_id": "s1", "doc_id": f"{split}-doc-{index}", "official_symbol": "NEUTRAL-1",
                              "text": text, "heading_chain": ["Neutral heading"],
                              "article_path": {"article": None}, "source_pages": [1],
                              "source_pdf": None, "sha256": digest(text)}],
    }
    label = {
        "id": case["id"],
        "assertions": [{"start": 0, "end": len(draft), "text": draft,
                        "status": status, "source_spans": [] if status == "insufficient" else [
                            {"chunk_id": "s1", "start": 0,
                             "end": len(text), "text": text, "sha256": digest(text)}]}],
        "requested_intents": [{"id": "i1", "text": "Neutral requested intent",
                               "coverage": "covered", "assertion_indices": [0]}],
        "allowed_limited_outcome": "none",
        "provenance": {"reviewers": ["reviewer-a", "reviewer-b"],
                       "adjudication_kind": "adjudicated", "adjudicator": "reviewer-c",
                       "development_overlap": False},
    }
    return case, label


def campaign():
    calibration, heldout, labels = [], [], []
    for split, size, target in (("calibration", 24, calibration), ("heldout", 48, heldout)):
        for index in range(size):
            status = ("supported", "contradicted", "insufficient")[index % 3]
            case, label = case_and_label(index, split, status)
            target.append(case)
            labels.append(label)
    return calibration, heldout, labels


def test_protocol_validation_module_is_available():
    assert importlib.util.find_spec(MODULE) is not None, "Protocol validation behavior is not implemented"


@pytest.fixture
def protocol():
    assert importlib.util.find_spec(MODULE) is not None, "Protocol validation behavior is not implemented"
    return __import__(MODULE, fromlist=["validate_case"])


def test_freeze_requires_24_and_48_and_three_balanced_strata(protocol):
    calibration, heldout, labels = campaign()
    result = protocol.freeze_protocol(calibration, heldout, labels, PIN)
    assert result["actual_counts"] == {"calibration": 24, "heldout": 48, "labels": 72}
    assert result["strata"] == {
        "calibration": {"supported": 8, "contradicted": 8, "insufficient": 8},
        "heldout": {"supported": 16, "contradicted": 16, "insufficient": 16},
    }
    assert result["eligible_for_independent_pilot"] is True
    with pytest.raises(ValueError, match="24 calibration and 48 heldout"):
        protocol.freeze_protocol(calibration[:-1], heldout, labels, PIN)
    labels[0]["assertions"][0]["status"] = "contradicted"
    with pytest.raises(ValueError, match="balanced strata"):
        protocol.freeze_protocol(calibration, heldout, labels, PIN)


@pytest.mark.parametrize("overlap,silver", [(True, False), (False, True), (True, True)])
def test_overlap_and_silver_never_independent(protocol, overlap, silver):
    calibration, heldout, labels = campaign()
    labels[0]["provenance"]["development_overlap"] = overlap
    if silver:
        labels[0]["provenance"].update(adjudication_kind="silver", adjudicator=None)
    result = protocol.freeze_protocol(calibration, heldout, labels, PIN)
    assert result["eligible_for_independent_pilot"] is False
    assert result["provenance_counts"] == {"silver": int(silver), "adjudicated": 72 - int(silver)}
    assert result["overlap"]["development_case_ids"] == (["calibration-0"] if overlap else [])


@pytest.mark.parametrize("field", ["labels", "gold", "expected_status", "stratum", "gold_answer"])
def test_model_input_excludes_labels_and_gold_fields(protocol, field):
    case, _ = case_and_label()
    case[field] = "secret"
    with pytest.raises(ValueError, match="unknown fields"):
        protocol.validate_case(case)


def test_nested_model_input_excludes_gold_fields(protocol):
    case, _ = case_and_label()
    case["context"][0]["gold"] = "secret"
    with pytest.raises(ValueError, match="unknown fields"):
        protocol.validate_case(case)


def test_dynamic_article_path_cannot_hide_gold_metadata(protocol):
    case, _ = case_and_label()
    case["original_sources"][0]["article_path"]["gold_answer"] = "secret"
    with pytest.raises(ValueError, match="label or gold"):
        protocol.validate_case(case)


def test_individually_valid_source_metadata_cannot_exceed_serialized_case_budget(protocol):
    case, _ = case_and_label()
    source = case["original_sources"][0]
    case["original_sources"] = [
        dict(source, chunk_id=f"s{i}", heading_chain=["h" * 1000] * 32,
             article_path={f"path{j}": "p" * 1000 for j in range(32)})
        for i in range(1, 21)
    ]
    assert len(json.dumps(case, ensure_ascii=False, separators=(",", ":"))) > 1280000
    with pytest.raises(ValueError, match="total character bound"):
        protocol.validate_case(case)


def test_canonical_serialized_case_accepts_exact_budget_and_rejects_one_more(protocol):
    case, _ = case_and_label()
    source = case["original_sources"][0]
    case["original_sources"] = [dict(source, chunk_id=f"s{i}", heading_chain=[])
                                for i in range(1, 21)]
    # Independent JSON encoding measures transmitted overhead, including escapes
    # and non-ASCII. No production size/hash helper constructs the expectation.
    case["raw_question"] = 'Neutral "question" about café?'
    for item in case["original_sources"]:
        for _ in range(32):
            item["heading_chain"].append("é")
            remaining = 100000 - len(json.dumps(case, ensure_ascii=False, separators=(",", ":")))
            item["heading_chain"][-1] += "é" * min(remaining, 999)
            if len(json.dumps(case, ensure_ascii=False, separators=(",", ":"))) == 100000:
                break
        else:
            continue
        break
    assert len(json.dumps(case, ensure_ascii=False, separators=(",", ":"))) == 100000
    assert protocol.validate_case(case)["original_sources"] == case["original_sources"]
    # Add to a field with ample headroom, isolating the aggregate cap.
    case["raw_question"] += "!"
    assert len(json.dumps(case, ensure_ascii=False, separators=(",", ":"))) == 100001
    with pytest.raises(ValueError, match="total character bound"):
        protocol.validate_case(case)


def test_mixed_case_uses_assertion_labels_not_whole_answer_vote(protocol):
    case, label = case_and_label()
    case["draft"] = "Alpha. Beta. Gamma."
    source_span = label["assertions"][0]["source_spans"]
    label["assertions"] = [
        {"start": 0, "end": 6, "text": "Alpha.", "status": "supported", "source_spans": source_span},
        {"start": 7, "end": 12, "text": "Beta.", "status": "insufficient", "source_spans": []},
        {"start": 13, "end": 19, "text": "Gamma.", "status": "contradicted", "source_spans": source_span},
    ]
    assert protocol.validate_label(label, case)["stratum"] == "contradicted"
    label["assertions"].pop()
    assert protocol.validate_label(label, case)["stratum"] == "insufficient"
    label["assertions"].pop()
    assert protocol.validate_label(label, case)["stratum"] == "supported"


@pytest.mark.parametrize("mutation", ["source_hash", "citation", "turn", "source_count", "chars", "assistant_role", "source_chars"])
def test_case_rejects_invalid_provenance_and_bounds(protocol, mutation):
    case, _ = case_and_label()
    if mutation == "source_hash":
        case["original_sources"][0]["sha256"] = "0" * 64
    elif mutation == "citation":
        case["actual_citations"] = ["missing"]
    elif mutation == "turn":
        case["context"] = [{"id": f"t{i}", "role": "user", "text": "Neutral context."}
                           for i in range(13)]
    elif mutation == "source_count":
        source = case["original_sources"][0]
        case["original_sources"] = [dict(source, chunk_id=f"s{i}") for i in range(1, 22)]
    elif mutation == "chars":
        case["raw_question"] = "a" * 8001
    elif mutation == "assistant_role":
        case["context"][0]["role"] = "assistant"
    else:
        case["original_sources"][0]["text"] = "a" * 20001
        case["original_sources"][0]["sha256"] = digest("a" * 20001)
    with pytest.raises(ValueError):
        protocol.validate_case(case)


@pytest.mark.parametrize("mutation", ["assertion_text", "offset", "source_text", "hash", "source_id", "intent_index", "reviewers", "segments", "intents", "whole_vote"])
def test_label_rejects_invalid_spans_intents_and_provenance(protocol, mutation):
    case, label = case_and_label()
    assertion = label["assertions"][0]
    span = assertion["source_spans"][0]
    if mutation == "assertion_text":
        assertion["text"] = "fabricated"
    elif mutation == "offset":
        assertion["start"] = True
    elif mutation == "source_text":
        span["text"] = "fabricated"
    elif mutation == "hash":
        span["sha256"] = "0" * 64
    elif mutation == "source_id":
        span["chunk_id"] = "missing"
    elif mutation == "intent_index":
        label["requested_intents"][0]["assertion_indices"] = [9]
    elif mutation == "reviewers":
        label["provenance"]["reviewers"] = ["reviewer-a", "reviewer-a"]
    elif mutation == "segments":
        case["draft"] = "a" * 33
        label["assertions"] = [dict(assertion, start=i, end=i + 1, text="a") for i in range(33)]
    elif mutation == "intents":
        intent = label["requested_intents"][0]
        label["requested_intents"] = [dict(intent, id=f"i{i}") for i in range(17)]
    else:
        label["expected_status"] = "supported"
    with pytest.raises(ValueError):
        protocol.validate_label(label, case)


def test_missing_labels_report_research_blocker_without_fabricating_adjudication(protocol):
    calibration, heldout, labels = campaign()
    result = protocol.freeze_protocol(calibration, heldout, labels[:-1], PIN)
    assert result["missing_label_ids"] == ["heldout-47"]
    assert result["actual_counts"]["labels"] == 71
    assert result["provenance_counts"]["adjudicated"] == 71
    assert result["eligible_for_independent_pilot"] is False


@pytest.mark.parametrize("mutation", ["duplicate_case", "duplicate_label", "orphan_label", "corpus"])
def test_freeze_rejects_split_leakage_and_invalid_identity(protocol, mutation):
    calibration, heldout, labels = campaign()
    pin = PIN
    if mutation == "duplicate_case":
        heldout[0]["id"] = calibration[0]["id"]
    elif mutation == "duplicate_label":
        labels[-1] = copy.deepcopy(labels[0])
    elif mutation == "orphan_label":
        labels[-1]["id"] = "orphan"
    else:
        pin = "a" * 64
    with pytest.raises(ValueError):
        protocol.freeze_protocol(calibration, heldout, labels, pin)


def test_freeze_hashes_are_order_invariant_and_bind_content(protocol):
    calibration, heldout, labels = campaign()
    original = copy.deepcopy((calibration, heldout, labels))
    result = protocol.freeze_protocol(calibration, heldout, labels, PIN)
    reordered = protocol.freeze_protocol(list(reversed(calibration)), list(reversed(heldout)), list(reversed(labels)), PIN)
    assert result["hashes"] == reordered["hashes"]
    assert result["shadow_only"] is True
    assert result["may_override_guard"] is False
    assert (calibration, heldout, labels) == original
    calibration[0]["raw_question"] += " changed"
    changed = protocol.freeze_protocol(calibration, heldout, labels, PIN)
    assert changed["hashes"]["calibration_sha256"] != result["hashes"]["calibration_sha256"]
    assert changed["hashes"]["protocol_sha256"] != result["hashes"]["protocol_sha256"]


def test_cross_split_content_overlap_prevents_independent_pilot(protocol):
    calibration, heldout, labels = campaign()
    heldout[0]["raw_question"] = calibration[0]["raw_question"]
    result = protocol.freeze_protocol(calibration, heldout, labels, PIN)
    assert result["eligible_for_independent_pilot"] is False
    assert result["overlap"]["cross_split_question_pairs"] == [["calibration-0", "heldout-0"]]


@pytest.mark.parametrize("field", ["family", "template_group"])
def test_cross_split_groups_remain_scoreable_but_never_independent(protocol, field):
    calibration, heldout, labels = campaign()
    heldout[0][field] = calibration[0][field]
    result = protocol.freeze_protocol(calibration, heldout, labels, PIN)
    assert result["actual_counts"]["heldout"] == 48
    assert result["eligible_for_independent_pilot"] is False
    assert result["overlap"][f"cross_split_{field}_pairs"] == [["calibration-0", "heldout-0"]]


def test_cross_split_document_overlap_blocks_independence_even_with_different_source_bodies(protocol):
    calibration, heldout, labels = campaign()
    heldout[0]["original_sources"][0]["doc_id"] = "calibration-doc-0"
    result = protocol.freeze_protocol(calibration, heldout, labels, PIN)
    assert result["actual_counts"] == {"calibration": 24, "heldout": 48, "labels": 72}
    assert result["overlap"]["cross_split_source_pairs"] == []
    assert result["eligible_for_independent_pilot"] is False
    assert result["overlap"]["cross_split_document_pairs"] == [["calibration-0", "heldout-0"]]
    assert result["overlap"]["cross_split_document_ids"] == ["calibration-doc-0"]
