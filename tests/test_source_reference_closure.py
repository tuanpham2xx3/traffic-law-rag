import copy
import hashlib

import pytest

from traffic_rag.runtime.source_reference_closure import ClosureLimits, build_source_reference_closure


def chunk(path, body="body", doc="TT-65-2024-BCA", sequence="0001"):
    return {"chunk_id": f"{doc}::{path}::{sequence}", "doc_id": doc,
            "official_symbol": "65/2024/TT-BCA", "text": body, "content_hash": "original-hash"}


def test_explicit_point_list_offsets_and_hash_are_preserved():
    source = chunk("dieu_6::khoan_5::diem_a", "Dẫn chiếu tại điểm a, điểm b khoản 3 Điều này;")
    a = chunk("dieu_6::khoan_3::diem_a")
    b = chunk("dieu_6::khoan_3::diem_b")
    corpus = [source, a, b]
    before = copy.deepcopy(corpus)
    result = build_source_reference_closure(corpus, [source["chunk_id"]])
    edge = result["edges"][0]
    assert edge["status"] == "resolved_collection"
    assert edge["target_ids"] == sorted([a["chunk_id"], b["chunk_id"]])
    assert source["text"][edge["span_start"]:edge["span_end"]] == edge["source_span"]
    assert edge["source_body_sha256"] == "sha256:" + hashlib.sha256(source["text"].encode()).hexdigest()
    assert edge["source_content_hash"] == "original-hash"
    assert corpus == before


def test_clause_reference_collects_all_children_and_explicit_article():
    source = chunk("dieu_8", "Theo khoản 3 Điều 6.")
    children = [chunk("dieu_6::khoan_3::diem_a"), chunk("dieu_6::khoan_3::diem_b")]
    other = chunk("dieu_6::khoan_4::diem_a")
    result = build_source_reference_closure([source, *children, other], [source["chunk_id"]])
    assert result["edges"][0]["target_ids"] == sorted(c["chunk_id"] for c in children)
    assert result["metrics"]["node_count"] == 3


@pytest.mark.parametrize("body,reason", [
    ("tại khoản 3 Điều 6 Nghị định 99/2024/NĐ-CP.", "external_document_scope_unresolved"),
    ("Nghị định 99/2024/NĐ-CP quy định tại khoản 3 Điều 6.", "external_document_scope_unresolved"),
    ("Sửa đổi nội dung: khoản 3 Điều này.", "amendment_context_unresolved"),
    ('Nội dung “khoản 3 Điều này” là trích dẫn.', "quoted_context_unresolved"),
    ("Điều 6", "bare_article_scope_unresolved"),
    ("Theo khoản 3", "article_scope_not_explicit"),
])
def test_unclear_external_and_amendment_scopes_fail_closed(body, reason):
    source = chunk("dieu_6::khoan_5", body)
    target = chunk("dieu_6::khoan_3")
    result = build_source_reference_closure([source, target], [source["chunk_id"]])
    assert result["metrics"]["node_count"] == 1
    assert result["edges"][0]["status"] == "unresolved"
    assert result["edges"][0]["refusal_reason"] == reason


def test_same_symbol_does_not_cross_doc_or_partition():
    source = chunk("dieu_6::khoan_5", "khoản 3 Điều này.")
    other = chunk("dieu_6::khoan_3", doc="TT-65-2024-BCA-P2")
    result = build_source_reference_closure([source, other], [source["chunk_id"]])
    assert result["edges"][0]["status"] == "missing"
    assert result["metrics"]["node_count"] == 1


def test_duplicate_ids_unknown_seeds_and_ambiguous_locations():
    source = chunk("dieu_6::khoan_5", "điểm a khoản 3 Điều này.")
    target = chunk("dieu_6::khoan_3::diem_a")
    with pytest.raises(ValueError, match="duplicate"):
        build_source_reference_closure([source, source], [source["chunk_id"]])
    with pytest.raises(ValueError, match="unknown"):
        build_source_reference_closure([source], ["unknown"])
    duplicate_location = chunk("dieu_6::khoan_3::diem_a", sequence="0002")
    result = build_source_reference_closure([source, target, duplicate_location], [source["chunk_id"]])
    assert result["edges"][0]["status"] == "ambiguous"
    assert result["metrics"]["node_count"] == 1


def test_incoming_bridge_attests_all_targets_and_loops_terminate():
    source = chunk("dieu_6::khoan_5", "điểm a, điểm b khoản 3 Điều này.")
    a = chunk("dieu_6::khoan_3::diem_a", "khoản 5 Điều này.")
    b = chunk("dieu_6::khoan_3::diem_b")
    result = build_source_reference_closure([source, a, b], [a["chunk_id"]], include_incoming=True)
    assert result["metrics"]["node_count"] == 3
    bridge = next(e for e in result["edges"] if e["source_id"] == source["chunk_id"])
    assert bridge["discovery"] == "incoming_bridge"
    assert bridge["target_ids"] == sorted([a["chunk_id"], b["chunk_id"]])
    assert result["semantic_support_assessed"] is False


@pytest.mark.parametrize("limits,status", [
    (ClosureLimits(max_nodes=2), "closure_budget_exceeded"),
    (ClosureLimits(max_characters=50), "closure_budget_exceeded"),
    (ClosureLimits(max_depth=0), "depth_limit"),
])
def test_bounded_collections_are_atomic(limits, status):
    source = chunk("dieu_6::khoan_5", "khoản 3 Điều này.")
    targets = [chunk("dieu_6::khoan_3::diem_a", "a" * 30), chunk("dieu_6::khoan_3::diem_b", "b" * 30)]
    result = build_source_reference_closure([source, *targets], [source["chunk_id"]], limits=limits)
    assert result["edges"][0]["status"] == status
    assert len(result["edges"][0]["target_ids"]) == 2
    assert result["metrics"]["node_count"] == 1


def test_incoming_scan_limit_is_visible_and_headers_are_not_references():
    source = chunk("dieu_6::khoan_3", "## Điều 6. Title")
    bridge = chunk("dieu_6::khoan_5", "khoản 3 Điều này.")
    result = build_source_reference_closure([source, bridge], [source["chunk_id"]], include_incoming=True,
                                            limits=ClosureLimits(max_scan_nodes=1))
    assert result["issues"] == [{"code": "incoming_scan_budget_exceeded", "incomplete": True}]
    assert result["edges"] == []


def test_points_with_vietnamese_dd_and_repeated_clauses():
    source = chunk("dieu_6::khoan_5", "các điểm c, d, đ, e khoản 3 và khoản 4 Điều này.")
    targets = [chunk(f"dieu_6::khoan_3::diem_{p}") for p in ("c", "d", "dd", "e")]
    targets.append(chunk("dieu_6::khoan_4"))
    unrelated = chunk("dieu_6::khoan_3::diem_a")
    result = build_source_reference_closure([source, *targets, unrelated], [source["chunk_id"]])
    edge = result["edges"][0]
    assert edge["status"] == "resolved_collection"
    assert edge["target_ids"] == sorted(t["chunk_id"] for t in targets)
    assert (source["doc_id"], "6", "4", None) in edge["target_locations"]
    assert (source["doc_id"], "6", "4", "e") not in edge["target_locations"]
    assert unrelated["chunk_id"] not in edge["target_ids"]


def test_ambiguous_point_clause_group_does_not_broaden():
    source = chunk("dieu_6::khoan_5", "các điểm c, d khoản 3, 4 Điều này.")
    targets = [chunk("dieu_6::khoan_3::diem_c"), chunk("dieu_6::khoan_4::diem_c")]
    result = build_source_reference_closure([source, *targets], [source["chunk_id"]])
    assert result["edges"][0]["refusal_reason"] == "ambiguous_point_clause_list"
    assert result["edges"][0]["target_ids"] == []
    assert result["metrics"]["node_count"] == 1


def test_missing_group_target_is_not_silently_accepted_in_incoming_mode():
    source = chunk("dieu_6::khoan_5", "các điểm c, d khoản 3 và khoản 4 Điều này.")
    c = chunk("dieu_6::khoan_3::diem_c")
    d = chunk("dieu_6::khoan_3::diem_d")
    result = build_source_reference_closure([source, c, d], [c["chunk_id"]], include_incoming=True)
    assert result["metrics"]["node_count"] == 1
    refusal = result["incoming_scan_refusals"][0]
    assert refusal["status"] == "missing"
    assert refusal["missing_locations"] == [(source["doc_id"], "6", "4", None)]
    assert refusal["target_ids"] == sorted([c["chunk_id"], d["chunk_id"]])


def test_body_or_exact_doc_identity_missing_fail_closed():
    source = chunk("dieu_6::khoan_5", "khoản 3 Điều này.")
    source["doc_id"] = "TT-OTHER"
    with pytest.raises(ValueError, match="identity"):
        build_source_reference_closure([source], [source["chunk_id"]])
    source["doc_id"] = "TT-65-2024-BCA"
    source["text"] = None
    with pytest.raises(ValueError, match="identity"):
        build_source_reference_closure([source], [source["chunk_id"]])


@pytest.mark.parametrize('separator', [' ', '  ', '\n'])
def test_generic_legal_knowledge_is_not_a_named_external_statute(separator):
    source = chunk('dieu_6::khoan_5',
                   'Kiểm tra kiến thức pháp' + separator + 'luật theo khoản 3 Điều này.')
    target = chunk('dieu_6::khoan_3')
    result = build_source_reference_closure([source, target], [source['chunk_id']])
    assert result['edges'][0]['status'] == 'resolved'
    assert result['edges'][0]['target_ids'] == [target['chunk_id']]


def test_generic_phrase_does_not_hide_a_real_external_law_in_same_scope():
    source = chunk('dieu_6::khoan_5',
                   'Kiến thức pháp luật theo khoản 3 Điều 6 của Luật Giao thông đường bộ.')
    target = chunk('dieu_6::khoan_3')
    result = build_source_reference_closure([source, target], [source['chunk_id']])
    assert result['edges'][0]['refusal_reason'] == 'external_document_scope_unresolved'
