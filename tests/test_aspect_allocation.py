import copy

import pytest

from traffic_rag.runtime.aspect_allocation import expand_neighbors, fuse_channels


def chunk(article="1", clause="1", point="a", serial="001", doc="D", **extra):
    atoms = [doc, "dieu_" + article]
    if clause is not None:
        atoms.append("khoan_" + clause)
    if point is not None:
        atoms.append("diem_" + point)
    return {"chunk_id": "::".join(atoms + [serial]), "doc_id": doc, "text": "source body " + serial,
            "article_path": {"article": "Điều " + article, "clause": clause, "point": point},
            "official_symbol": "symbol", "source_md": "source.md", "effective_date": "2025-01-01",
            "status_hint": "in_force", "validity": {"effective_date": "2025-01-01"}, **extra}


def strip(row):
    return {k: v for k, v in row.items() if k != "allocation_provenance"}


def test_rrf_weights_raw_ranks_and_original_channel_preserved():
    a, b, c = chunk(serial="a"), chunk(serial="b"), chunk(serial="c")
    result = fuse_channels({"aspect_1": [b, c], "original": [a, a, b]})
    assert result[0]["chunk_id"] == b["chunk_id"]
    b_proof = result[0]["allocation_provenance"]
    assert b_proof["rrf_score"] == pytest.approx(2 / 63 + 1 / 61)
    assert b_proof["channels"] == [{"channel": "original", "raw_rank": 3, "weight": 2},
                                   {"channel": "aspect_1", "raw_rank": 1, "weight": 1}]
    assert all(not x["allocation_provenance"]["semantic_relevance_established"] for x in result)


def test_channel_mapping_order_does_not_change_result_and_inputs_untouched():
    a, b = chunk(serial="a"), chunk(serial="b")
    channels = {"original": [a], "aspect_2": [b], "aspect_1": [b]}
    before = copy.deepcopy(channels)
    assert fuse_channels(channels) == fuse_channels(dict(reversed(list(channels.items()))))
    assert channels == before


def test_original_only_order_and_cap():
    rows = [chunk(serial=str(i)) for i in range(60)]
    result = fuse_channels({"original": rows})
    assert len(result) == 50
    assert [strip(x) for x in result] == rows[:50]


@pytest.mark.parametrize("channels", [{}, {"aspect_1": []}, {"original": [], "aspect_5": []},
                                      {"original": [], "relevant_chunk_ids": []}])
def test_invalid_channels_and_no_gold(channels):
    with pytest.raises(ValueError):
        fuse_channels(channels)


@pytest.mark.parametrize("cap", [0, 51, -1, True, 1.5])
def test_invalid_cap(cap):
    with pytest.raises(ValueError):
        fuse_channels({"original": []}, cap)


def test_conflicting_same_id_not_silently_collapsed():
    a = chunk()
    b = {**a, "text": "different source"}
    with pytest.raises(ValueError, match="Conflicting"):
        fuse_channels({"original": [a], "aspect_1": [b]})


def test_gold_records_rejected():
    with pytest.raises(ValueError, match="Gold"):
        fuse_channels({"original": [chunk(expected_answer="leak")]})


def test_parent_before_sibling_d_vs_dd_not_prefix_match():
    seed = chunk(point="d")
    sibling = chunk(point="dd", serial="002")
    parent = chunk(point=None, serial="003")
    wrong_clause = chunk(clause="10", point="d", serial="004")
    corpus = [seed, sibling, parent, wrong_clause]
    result = expand_neighbors(fuse_channels({"original": [seed]}), corpus)
    assert [r["chunk_id"] for r in result] == [seed["chunk_id"], parent["chunk_id"], sibling["chunk_id"]]
    assert result[1]["allocation_provenance"]["structural_relation"] == "parent_clause"
    assert result[2]["allocation_provenance"]["structural_relation"] == "sibling_point"
    assert strip(result[1]) == parent and strip(result[2]) == sibling


@pytest.mark.parametrize("change", [{"doc_id": "OTHER"}, {"effective_date": "2030-01-01"},
    {"validity": {"effective_date": "2030-01-01"}}, {"end_date": "2030-01-01"},
    {"status_hint": "repealed"}, {"source_md": "other.md"}])
def test_wrong_doc_date_status_source_not_expanded(change):
    seed = chunk()
    neighbour = chunk(point="b", serial="002", **change)
    result = expand_neighbors([seed], [seed, neighbour])
    assert len(result) == 1


def test_article_number_and_point_metadata_must_agree():
    seed = chunk()
    bad = chunk(point="b", serial="002")
    bad["article_path"]["article"] = "Điều 11"
    assert len(expand_neighbors([seed], [seed, bad])) == 1


def test_bound_two_per_seed_and_ten_total_round_robin():
    seeds = [chunk(article=str(i), serial=str(i)) for i in range(1, 7)]
    neighbours = [chunk(article=str(i), point=p, serial=f"{i}{p}") for i in range(1, 7) for p in "bcdef"]
    result = expand_neighbors(seeds, seeds + neighbours)
    added = result[len(seeds):]
    assert len(added) == 10
    counts = {}
    for row in added:
        sid = row["allocation_provenance"]["seed_id"]
        counts[sid] = counts.get(sid, 0) + 1
        assert row["allocation_provenance"]["hop"] == 1
        assert not row["allocation_provenance"]["semantic_relevance_established"]
    assert max(counts.values()) <= 2


def test_full_pool_reserves_slots_without_dropped_or_expanded_seeds():
    seeds = [chunk(article=str(i), serial=str(i)) for i in range(50)]
    retained_neighbours = [chunk(article=str(i), point="b", serial=f"b{i}") for i in range(10)]
    tail_neighbour = chunk(article="49", point="b", serial="tail")
    corpus = seeds + retained_neighbours + [tail_neighbour]
    before = copy.deepcopy(corpus)
    result = expand_neighbors(seeds, corpus)
    assert len(result) == 50
    assert [strip(x) for x in result[:40]] == seeds[:40]
    assert len([x for x in result if "allocation_provenance" in x]) == 10
    assert tail_neighbour["chunk_id"] not in [r["chunk_id"] for r in result]
    assert corpus == before


def test_unused_reservation_restores_direct_tail():
    seeds = [chunk(article=str(i), serial=str(i)) for i in range(50)]
    neighbour = chunk(article="0", point="b", serial="new")
    result = expand_neighbors(seeds, seeds + [neighbour])
    assert len(result) == 50
    assert [strip(x) for x in result[:49]] == seeds[:49]
    assert result[-1]["chunk_id"] == neighbour["chunk_id"]


def test_no_recursive_expansion_or_duplicate_seeds():
    seed = chunk()
    expanded = {**seed, "allocation_provenance": {"direct_retrieval": False}}
    with pytest.raises(ValueError, match="directly"):
        expand_neighbors([expanded], [seed])
    with pytest.raises(ValueError, match="unique"):
        expand_neighbors([seed, seed], [seed])


def test_missing_source_or_duplicate_corpus_identity_fails_closed():
    seed = chunk()
    with pytest.raises(ValueError, match="source-attested"):
        expand_neighbors([seed], [])
    with pytest.raises(ValueError, match="duplicate"):
        expand_neighbors([seed], [seed, seed])


@pytest.mark.parametrize("limit", [-1, 11, True])
def test_bad_expansion_limit(limit):
    with pytest.raises(ValueError):
        expand_neighbors([], [], limit)


def test_zero_limit_and_overbudget_pool():
    seed = chunk()
    assert expand_neighbors([seed], [seed], 0) == [seed]
    with pytest.raises(ValueError, match="exceeds"):
        expand_neighbors([seed] * 51, [seed])


def test_clause_parent_and_sibling_only_not_arbitrary_child():
    seed = chunk(clause="2", point=None)
    parent = chunk(clause=None, point=None, serial="parent")
    sibling = chunk(clause="3", point=None, serial="sibling")
    child = chunk(clause="2", point="a", serial="child")
    result = expand_neighbors([seed], [seed, child, sibling, parent])
    assert [r["chunk_id"] for r in result] == [seed["chunk_id"], parent["chunk_id"], sibling["chunk_id"]]


def test_table_or_unknown_locator_atoms_do_not_expand():
    seed = chunk()
    neighbour = chunk(point="b", serial="002")
    neighbour["chunk_id"] = neighbour["chunk_id"].replace("::002", "::table_1::002")
    assert len(expand_neighbors([seed], [seed, neighbour])) == 1


def legacy_expansion_for_parity(pool, corpus, limit):
    """Frozen simple scan policy, independent of optimized index selection."""
    from traffic_rag.runtime.aspect_allocation import _relation, VERSION
    seen = {row["chunk_id"] for row in pool}
    seeds = pool[:min(len(pool), 50 - limit)]
    choices = []
    for seed in seeds:
        pairs = [(kind, row["chunk_id"]) for row in corpus if row["chunk_id"] not in seen
                 and (kind := _relation(seed, row)) is not None]
        choices.append(sorted(pairs, key=lambda pair: (not pair[0].startswith("parent"), pair[1])))
    indexed = {row["chunk_id"]: row for row in corpus}
    used, expanded = set(seen), []
    for _ in range(2):
        for seed, pairs in zip(seeds, choices):
            available = next(((kind, cid) for kind, cid in pairs if cid not in used), None)
            if available is None or len(expanded) >= limit:
                continue
            kind, cid = available
            used.add(cid)
            row = copy.deepcopy(indexed[cid])
            row["allocation_provenance"] = {"version": VERSION, "direct_retrieval": False,
                "seed_id": seed["chunk_id"], "structural_relation": kind, "hop": 1,
                "semantic_relevance_established": False, "current_legal_validity_established": False}
            expanded.append(row)
    return copy.deepcopy(pool[:50 - len(expanded)]) + expanded


@pytest.mark.parametrize("limit", [0, 1, 4, 10])
def test_grouped_index_exact_parity_with_simple_scan(limit):
    seeds = [chunk(article=str(i), serial=f"s{i}") for i in range(50)]
    neighbours = [chunk(article=str(i), point=p, serial=f"{i}{p}") for i in range(50) for p in "bcd"]
    parents = [chunk(article=str(i), point=None, serial=f"p{i}") for i in range(50)]
    excluded = [chunk(article=str(i), point="f", serial=f"x{i}", effective_date="2030-01-01") for i in range(50)]
    corpus = list(reversed(seeds + neighbours + parents + excluded))
    pool = fuse_channels({"original": seeds})
    assert expand_neighbors(pool, corpus, limit) == legacy_expansion_for_parity(pool, corpus, limit)


def test_corpus_location_and_signature_parsed_once_per_call(monkeypatch):
    from traffic_rag.runtime import aspect_allocation as module
    seeds = [chunk(article=str(i), serial=f"s{i}") for i in range(50)]
    others = [chunk(article=str(i + 100), serial=f"o{i}") for i in range(500)]
    counts = {"location": 0, "signature": 0}
    location, signature = module._location, module._signature
    def counted_location(row):
        counts["location"] += 1
        return location(row)
    def counted_signature(row):
        counts["signature"] += 1
        return signature(row)
    monkeypatch.setattr(module, "_location", counted_location)
    monkeypatch.setattr(module, "_signature", counted_signature)
    expand_neighbors(seeds, seeds + others, 10)
    assert counts == {"location": 550 + 40, "signature": 550 + 40}
