from traffic_rag.runtime.legal_candidate_selector import select_claim_aware_evidence


def test_candidate_pool_ids_are_valid_retrieval_provenance() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _retrieval_signals

    ranks, scores = _retrieval_signals({
        "ranked_chunks": [{"chunk_id": "top", "rank": 1, "score": 2.0}],
        "candidate_pool_ids": ["top", {"chunk_id": "expanded"}],
    })

    assert ranks == {"top": 1, "expanded": 2}
    assert scores == {"top": 2.0, "expanded": 0.0}


def test_document_locked_pool_prefers_explicitly_named_document() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _document_locked_pool

    pool = [
        {"doc_id": "ND-168-2024", "chunk_id": "ND-168-2024::dieu_7::0001"},
        {"doc_id": "ND-238-2026", "chunk_id": "ND-238-2026::dieu_7::0002"},
    ]
    locked, doc_id = _document_locked_pool("Theo Nghị định 238/2026/NĐ-CP quy định thế nào?", pool)
    assert doc_id == "ND-238-2026"
    assert [row["doc_id"] for row in locked] == ["ND-238-2026"]


def test_document_locked_pool_falls_back_when_named_document_is_not_retrieved() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _document_locked_pool

    pool = [{"doc_id": "ND-168-2024", "chunk_id": "ND-168-2024::dieu_7::0001"}]
    locked, doc_id = _document_locked_pool("Theo Thông tư 105/2026/TT-BCA quy định thế nào?", pool)
    assert doc_id is None
    assert locked == pool


def test_document_locked_pool_does_not_lock_cross_document_amendment_query() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _document_locked_pool

    pool = [
        {"doc_id": "TT-65-2024-BCA", "chunk_id": "TT-65-2024-BCA::dieu_6::0001"},
        {"doc_id": "TT-13-2025-BCA-P1", "chunk_id": "TT-13-2025-BCA-P1::dieu_6::0002"},
    ]
    locked, doc_id = _document_locked_pool(
        "Thong tu 65/2024/TT-BCA duoc sua doi boi Thong tu 13/2025/TT-BCA", pool,
    )
    assert doc_id is None
    assert locked == pool


def test_location_locked_pool_prefers_explicit_article_and_clause() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _location_locked_pool

    pool = [
        {"doc_id": "TT-79-2024-BCA", "chunk_id": "TT-79-2024-BCA::dieu_20::khoan_2::0001", "article_path": {"article": "Điều 20", "clause": "2"}},
        {"doc_id": "TT-79-2024-BCA", "chunk_id": "TT-79-2024-BCA::dieu_6::khoan_2::0002", "article_path": {"article": "Điều 6", "clause": "2"}},
    ]
    locked, location = _location_locked_pool(
        "Theo Thông tư 79/2024/TT-BCA, khoản 2 Điều 20 quy định thế nào?", pool,
    )
    assert location == "TT-79-2024-BCA:clause"
    assert [row["chunk_id"] for row in locked] == [pool[0]["chunk_id"]]


def test_location_locked_pool_does_not_lock_penalty_reference() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _location_locked_pool

    pool = [
        {"doc_id": "ND-168-2024", "chunk_id": "ND-168-2024::dieu_20::khoan_2::0001", "article_path": {"article": "Điều 20", "clause": "2"}},
        {"doc_id": "ND-168-2024", "chunk_id": "ND-168-2024::dieu_32::khoan_5::0002", "article_path": {"article": "Điều 32", "clause": "5"}},
    ]
    locked, location = _location_locked_pool(
        "Theo khoản 2 Điều 20 Nghị định 168/2024, chủ xe bị phạt bao nhiêu?", pool,
    )
    assert location is None
    assert locked == pool


def test_location_locked_pool_does_not_lock_amendment_reference() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _location_locked_pool

    pool = [
        {"doc_id": "TT-51-2025-BCA", "chunk_id": "TT-51-2025-BCA::dieu_1::0001", "article_path": {"article": "Điều 1"}},
        {"doc_id": "TT-79-2024-BCA", "chunk_id": "TT-79-2024-BCA::dieu_4::khoan_2::0002", "article_path": {"article": "Điều 4", "clause": "2"}},
    ]
    locked, location = _location_locked_pool(
        "Thông tư 51/2025 sửa đổi khoản 2 Điều 4 Thông tư 79/2024 thế nào?", pool,
    )
    assert location is None
    assert locked == pool


def test_reviewed_dossier_bundle_does_not_override_parameter_update_question() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _reviewed_article_bundle

    pool = [
        {
            "chunk_id": "TT-47-2024-BGTVT::dieu_7::0001",
            "doc_id": "TT-47-2024-BGTVT",
            "text": "Hồ sơ đề nghị kiểm định lần đầu gồm giấy tờ phải nộp và xuất trình.",
            "article_path": {"article": "Điều 7"},
        },
        {
            "chunk_id": "TT-47-2024-BGTVT::dieu_16::khoan_3::0098",
            "doc_id": "TT-47-2024-BGTVT",
            "text": "Bổ sung thông số kỹ thuật bị thiếu, 02 ảnh chụp phương tiện và cập nhật vào phần mềm quản lý kiểm định.",
            "article_path": {"article": "Điều 16", "clause": "3"},
        },
    ]
    query = (
        "Theo Thông tư 47/2024/TT-BGTVT, ở lần kiểm định sau miễn kiểm định lần đầu, "
        "cơ sở đăng kiểm phải bổ sung thông số kỹ thuật, 02 ảnh chụp phương tiện "
        "và cập nhật vào phần mềm quản lý kiểm định như thế nào?"
    )

    assert _reviewed_article_bundle(query, pool) == ()


def test_location_locked_pool_does_not_lock_cross_reference_location() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _location_locked_pool

    pool = [
        {"doc_id": "ND-165-2024", "chunk_id": "ND-165-2024::dieu_48::khoan_2::0001", "article_path": {"article": "Điều 48", "clause": "2"}},
        {"doc_id": "ND-165-2024", "chunk_id": "ND-165-2024::dieu_49::0002", "article_path": {"article": "Điều 49"}},
    ]
    locked, location = _location_locked_pool(
        "Theo Nghị định 165, xử lý thế nào theo quy định tại khoản 2 Điều 48?", pool,
    )
    assert location is None
    assert locked == pool


def test_amendment_bundle_uses_replacement_text_and_point_siblings() -> None:
    chunks = [
        _chunk("TT-51-2025-BCA::dieu_1::khoan_2::diem_a::0001", "Sửa đổi điểm a về loại xe thứ nhất.", article="Điều 1", clause="2", rank=4),
        _chunk("TT-51-2025-BCA::dieu_1::khoan_2::diem_b::0002", "Điểm b về loại xe thứ hai.", article="Điều 1", clause="2", rank=5),
        _chunk("TT-79-2024-BCA::dieu_4::khoan_2::0003", "Nội dung cũ của khoản 2 Điều 4.", article="Điều 4", clause="2", rank=1),
    ]
    retrieval = _retrieval(chunks)
    retrieval["retrieved_chunk_ids"] = [chunks[0]["chunk_id"], chunks[2]["chunk_id"], chunks[1]["chunk_id"]]
    result = select_claim_aware_evidence(
        "Theo Thông tư 51/2025/TT-BCA, khoản 2 Điều 4 Thông tư 79/2024 được sửa đổi, bổ sung như thế nào?",
        retrieval,
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.reason_code == "amendment_replacement_bundle_satisfied"
    assert result.admitted_chunk_ids == (chunks[0]["chunk_id"], chunks[1]["chunk_id"])


def test_amendment_bundle_collects_all_phrase_removal_provisions() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _amendment_evidence_bundle

    chunks = [
        {"chunk_id": "TT-51-2025-BCA::dieu_3::0016", "doc_id": "TT-51-2025-BCA", "text": "Dieu khoan thi hanh.", "content_hash": "sha256:a", "article_path": {"article": "Dieu 3"}},
        {"chunk_id": "TT-51-2025-BCA::dieu_37::khoan_5::0011", "doc_id": "TT-51-2025-BCA", "text": "Bo cum tu truc thuoc Trung uong tai khoan 2 Dieu 40.", "content_hash": "sha256:b", "article_path": {"article": "Dieu 37", "clause": "5"}},
        {"chunk_id": "TT-51-2025-BCA::dieu_37::khoan_6::0012", "doc_id": "TT-51-2025-BCA", "text": "Bo cum tu truc thuoc TW tai cac mau DKX07/79, DKX08/79, DKX09/79.", "content_hash": "sha256:c", "article_path": {"article": "Dieu 37", "clause": "6"}},
    ]
    result = _amendment_evidence_bundle(
        "Theo Thong tu 51 2025, viec bai bo cum tu truc thuoc Trung uong ap dung o dau?",
        chunks,
        tuple(chunk["chunk_id"] for chunk in chunks),
    )
    assert [chunk["chunk_id"] for chunk in result] == [chunks[1]["chunk_id"], chunks[2]["chunk_id"]]


def test_amendment_bundle_matches_referenced_old_location_inside_replacement_text() -> None:
    from traffic_rag.runtime.legal_candidate_selector import _amendment_evidence_bundle

    chunks = [
        {
            "chunk_id": "TT-51-2025-BCA::dieu_1::khoan_1::diem_a::0003",
            "doc_id": "TT-51-2025-BCA",
            "text": "Sua doi, bo sung khoan 8 Dieu 3 ve nguoi trung dau gia bien so xe.",
            "content_hash": "sha256:a",
            "article_path": {"article": "Dieu 1", "clause": "1", "point": "a"},
        },
        {
            "chunk_id": "TT-51-2025-BCA::dieu_1::khoan_1::diem_b::0004",
            "doc_id": "TT-51-2025-BCA",
            "text": "Sua doi, bo sung khoan 9 Dieu 3 ve to chuc, ca nhan trong nuoc.",
            "content_hash": "sha256:b",
            "article_path": {"article": "Dieu 1", "clause": "1", "point": "b"},
        },
        {
            "chunk_id": "TT-51-2025-BCA::dieu_3::0016",
            "doc_id": "TT-51-2025-BCA",
            "text": "Dieu 3. Dieu khoan thi hanh.",
            "content_hash": "sha256:c",
            "article_path": {"article": "Dieu 3"},
        },
    ]

    result = _amendment_evidence_bundle(
        "Thong tu 51/2025/TT-BCA sua doi khoan 8 va khoan 9 Dieu 3 nhu the nao?",
        chunks,
        tuple(chunk["chunk_id"] for chunk in chunks),
    )

    assert [chunk["chunk_id"] for chunk in result] == [
        chunks[0]["chunk_id"],
        chunks[1]["chunk_id"],
    ]


def test_exhaustive_bundle_uses_exact_licence_class_not_prefix() -> None:
    chunks = [
        _chunk("LAW-TTATGTDB-2024-P2::dieu_57::khoan_1::diem_p::0001", "Giấy phép lái xe hạng DE cấp cho người lái các loại xe hạng D kéo rơ moóc.", article="Điều 57", clause="1", rank=1),
        _chunk("LAW-TTATGTDB-2024-P2::dieu_57::khoan_1::diem_i::0002", "Giấy phép lái xe hạng D được cấp cho người lái các loại xe ô tô chở người trên 29 chỗ.", article="Điều 57", clause="1", rank=2),
    ]
    result = select_claim_aware_evidence(
        "Giấy phép lái xe hạng D được cấp cho người lái các loại xe nào?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.reason_code == "exhaustive_sibling_bundle_satisfied"
    assert result.admitted_chunk_ids == (chunks[1]["chunk_id"],)


def test_exhaustive_bundle_expands_points_in_same_clause_only() -> None:
    chunks = [
        _chunk(f"LAW-TTATGTDB-2024-P2::dieu_39::khoan_6::diem_{point}::{index:04d}", f"{point}) Trường hợp phải thu hồi chứng nhận đăng ký xe, biển số xe thứ {index}.", article="Điều 39", clause="6", rank=index)
        for index, point in enumerate(("a", "b", "c", "d", "dd", "e"), start=1)
    ]
    chunks.append(_chunk("LAW-TTATGTDB-2024-P2::dieu_39::khoan_2::diem_a::0099", "Trường hợp đăng ký khác.", article="Điều 39", clause="2", rank=7))
    result = select_claim_aware_evidence(
        "Liệt kê tất cả các trường hợp phải thu hồi đăng ký xe",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.reason_code == "exhaustive_sibling_bundle_satisfied"
    assert len(result.admitted_chunk_ids) == 6
    assert all("::khoan_6::" in chunk_id for chunk_id in result.admitted_chunk_ids)


def test_exhaustive_bundle_expands_article_when_question_asks_all_contents() -> None:
    chunks = [
        _chunk("LAW-X::dieu_8::0001", "Dieu 8. Nguyen tac va noi dung hop tac quoc te.", article="Dieu 8", rank=1),
        _chunk("LAW-X::dieu_8::khoan_1::0002", "1. Nguyen tac thuc hien hop tac quoc te.", article="Dieu 8", clause="1", rank=2),
        _chunk("LAW-X::dieu_8::khoan_2::diem_a::0003", "a) Trao doi thong tin.", article="Dieu 8", clause="2", rank=3),
    ]
    result = select_claim_aware_evidence(
        "Theo Dieu 8, nguyen tac va cac noi dung hop tac quoc te duoc quy dinh nhu the nao?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.reason_code == "exhaustive_sibling_bundle_satisfied"
    assert result.admitted_chunk_ids == tuple(chunk["chunk_id"] for chunk in chunks)


def test_exhaustive_bundle_understands_components_wording_and_definition_anchor() -> None:
    chunks = [
        _chunk(
            "ND-165-2024::dieu_64::khoan_2::diem_a::0001",
            "a) Hệ thống quản lý tài sản kết cấu hạ tầng đường bộ.",
            article="Điều 64",
            clause="2",
            rank=1,
        ),
        _chunk(
            "ND-241-2026::dieu_24::khoan_2::diem_a::0002",
            "2. Hệ thống quản lý giao thông thông minh bao gồm các cấu thành sau: a) Hệ thống điều hành giao thông.",
            article="Điều 24",
            clause="2",
            rank=2,
        ),
        _chunk(
            "ND-241-2026::dieu_24::khoan_2::diem_b::0003",
            "2. Hệ thống quản lý giao thông thông minh bao gồm các cấu thành sau: b) Hệ thống thanh toán điện tử.",
            article="Điều 24",
            clause="2",
            rank=3,
        ),
    ]
    chunks[0]["doc_role"] = "implementing_decree"
    chunks[1]["doc_role"] = "amending_decree"
    chunks[2]["doc_role"] = "amending_decree"
    result = select_claim_aware_evidence(
        "Hệ thống quản lý giao thông thông minh bao gồm các cấu thành nào?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.reason_code == "reviewed_article_bundle_satisfied"
    assert result.admitted_chunk_ids == (chunks[1]["chunk_id"], chunks[2]["chunk_id"])


def test_exhaustive_bundle_keeps_explicit_clause_range_in_order() -> None:
    chunks = [
        _chunk(
            f"LAW-TTATGTDB-2024-P1::dieu_9::khoan_{clause}::{clause:04d}",
            f"{clause}. Các hành vi bị nghiêm cấm bao gồm nội dung số {clause}.",
            article="Điều 9",
            clause=str(clause),
            rank=30 - clause,
        )
        for clause in range(23, 29)
    ]
    result = select_claim_aware_evidence(
        "Các hành vi từ khoản 23 đến khoản 28 Điều 9 Luật Trật tự, an toàn giao thông đường bộ bao gồm những nội dung nào?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.reason_code == "exhaustive_sibling_bundle_satisfied"
    assert result.admitted_chunk_ids == tuple(chunk["chunk_id"] for chunk in chunks)


def test_penalty_bundle_prefers_owner_over_driver() -> None:
    chunks = [
        _chunk("ND-168-2024::dieu_13::khoan_6::diem_b::0001", "Phạt người điều khiển xe có kiểm định hết hiệu lực từ 01 tháng trở lên.", article="Điều 13", clause="6", rank=1),
        _chunk("ND-168-2024::dieu_32::khoan_11::diem_a::0002", "Phạt chủ xe ô tô đưa xe có kiểm định hết hiệu lực từ 01 tháng trở lên tham gia giao thông.", article="Điều 32", clause="11", rank=2),
    ]
    result = select_claim_aware_evidence(
        "Chủ xe ô tô đưa xe có kiểm định hết hiệu lực 02 tháng thì bị phạt bao nhiêu?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.reason_code == "penalty_constraints_satisfied"
    assert result.admitted_chunk_ids == (chunks[1]["chunk_id"],)


def test_penalty_bundle_keeps_requested_remedy_from_same_article() -> None:
    chunks = [
        _chunk(
            "ND-238-2026::dieu_11::khoan_1::diem_b::0039",
            "Phat tu 10.000.000 dong den 12.000.000 dong doi voi to chuc la chu xe o to dau ke khong lap thiet bi ghi nhan hinh anh nguoi lai xe.",
            article="Dieu 11",
            clause="1",
            rank=1,
        ),
        _chunk(
            "ND-238-2026::dieu_11::khoan_4::0042",
            "Bien phap khac phuc hau qua: buoc lap dat thiet bi ghi nhan hinh anh nguoi lai xe tren xe theo dung quy dinh.",
            article="Dieu 11",
            clause="4",
            rank=12,
        ),
    ]
    result = select_claim_aware_evidence(
        "To chuc la chu xe o to dau ke bi phat bao nhieu va phai thuc hien bien phap khac phuc hau qua gi?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.reason_code == "penalty_constraints_satisfied"
    assert result.admitted_chunk_ids == (chunks[0]["chunk_id"], chunks[1]["chunk_id"])


def test_penalty_bundle_keeps_named_article_heading_for_exception_scope() -> None:
    chunks = [
        _chunk("ND-168-2024::dieu_9::0271", "Điều 9. Xử phạt người điều khiển xe đạp.", article="Điều 9", rank=2),
        _chunk("ND-168-2024::dieu_9::khoan_1::diem_c::0274", "Phạt từ 100.000 đồng đến 200.000 đồng đối với người điều khiển xe đạp không chấp hành chỉ dẫn biển báo hiệu.", article="Điều 9", clause="1", rank=1),
    ]
    result = select_claim_aware_evidence(
        "Trừ các trường hợp ngoại lệ theo quy định tại Điều 9, người điều khiển xe đạp không chấp hành chỉ dẫn biển báo hiệu bị phạt bao nhiêu?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.reason_code == "penalty_constraints_satisfied"
    assert result.admitted_chunk_ids == (chunks[1]["chunk_id"], chunks[0]["chunk_id"])


def test_penalty_bundle_prefers_exact_referenced_offence() -> None:
    chunks = [
        _chunk("ND-168-2024::dieu_32::khoan_6::0001", "Phạt chủ phương tiện khi người làm công vi phạm khoản 4 Điều 20.", article="Điều 32", clause="6", rank=1),
        _chunk("ND-168-2024::dieu_32::khoan_5::0002", "Phạt chủ phương tiện khi người làm công vi phạm khoản 2 Điều 20.", article="Điều 32", clause="5", rank=2),
    ]
    result = select_claim_aware_evidence(
        "Chủ phương tiện giao xe cho người làm công vi phạm khoản 2 Điều 20 thì bị phạt bao nhiêu?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.admitted_chunk_ids == (chunks[1]["chunk_id"],)


def test_penalty_bundle_keeps_specific_vehicle_type() -> None:
    chunks = [
        _chunk("ND-168-2024::dieu_6::khoan_4::diem_e::0001", "Phạt người điều khiển xe ô tô lùi xe không quan sát.", article="Điều 6", clause="4", rank=1),
        _chunk("ND-168-2024::dieu_7::khoan_1::diem_c::0002", "Phạt người điều khiển xe mô tô ba bánh lùi xe không quan sát hai bên phía sau.", article="Điều 7", clause="1", rank=2),
    ]
    result = select_claim_aware_evidence(
        "Người điều khiển xe mô tô ba bánh lùi xe không quan sát bị phạt bao nhiêu?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.admitted_chunk_ids == (chunks[1]["chunk_id"],)


def test_penalty_bundle_prefers_explicit_action_over_shared_actor_heading() -> None:
    chunks = [
        _chunk("ND-168-2024::dieu_12::khoan_5::diem_a::0001", "Phạt người được chở trên xe mô tô có hành vi đứng trên yên hoặc ngồi trên tay lái.", article="Điều 12", clause="5", rank=1),
        _chunk("ND-168-2024::dieu_12::khoan_5::diem_b::0002", "Phạt người được chở trên xe mô tô không đội mũ bảo hiểm.", article="Điều 12", clause="5", rank=2),
    ]
    result = select_claim_aware_evidence(
        "Mức phạt đối với người được chở trên xe mô tô có hành vi đứng trên yên xe là bao nhiêu?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.admitted_chunk_ids == (chunks[0]["chunk_id"],)


def test_penalty_bundle_keeps_both_vehicle_classes_for_horn_at_night() -> None:
    chunks = [
        _chunk("ND-168-2024::dieu_5::khoan_6::0001", "Nguoi dieu khien xe o to hoac xe mo to bi tuoc giay phep.", article="Dieu 5", clause="6", rank=1),
        _chunk("ND-168-2024::dieu_6::khoan_1::diem_dd::0002", "Phat xe o to su dung coi trong thoi gian tu 22 gio den 05 gio trong khu dong dan cu, tru xe uu tien.", article="Dieu 6", clause="1", rank=2),
        _chunk("ND-168-2024::dieu_7::khoan_1::diem_i::0003", "Phat xe mo to su dung coi trong thoi gian tu 22 gio den 05 gio trong khu dong dan cu, tru xe uu tien.", article="Dieu 7", clause="1", rank=3),
    ]
    result = select_claim_aware_evidence(
        "Luc 23 gio trong khu dong dan cu, nguoi dieu khien xe o to va xe mo to su dung coi bi phat bao nhieu, co ngoai le xe uu tien khong?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.admitted_chunk_ids == (chunks[1]["chunk_id"], chunks[2]["chunk_id"])


def test_reviewed_bundle_prefers_photo_requirement_for_auditor_course() -> None:
    chunks = [
        _chunk("ND-165-2024::dieu_44::khoan_2::diem_a::0001", "Don dang ky hoc tham tra vien theo mau.", article="Dieu 44", clause="2", rank=1),
        _chunk("ND-165-2024::dieu_44::khoan_2::diem_b::0002", "Hai anh mau co 04 cm x 06 cm.", article="Dieu 44", clause="2", rank=2),
    ]
    result = select_claim_aware_evidence(
        "Hoc vien nop truc tiep can anh the so luong va kich co nao theo Nghi dinh 165 2024?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.admitted_chunk_ids == (chunks[1]["chunk_id"],)


def test_reviewed_bundle_keeps_temporary_road_use_rules_and_prohibition() -> None:
    points = ("c", "d", "dd", "e", "g", "h")
    texts = (
        "Tap ket rac thai va vat lieu xay dung.",
        "To chuc tang le.",
        "To chuc dam cuoi.",
        "Trong giu phuong tien.",
        "Duoc dung long duong huyen, xa, thon va do thi tru duong pho chinh.",
        "Khong duoc dung long duong, via he duong cao toc va quoc lo.",
    )
    chunks = [
        _chunk(f"ND-165-2024::dieu_21::khoan_1::diem_{point}::{index:04d}", text, article="Dieu 21", clause="1", rank=index)
        for index, (point, text) in enumerate(zip(points, texts), start=1)
    ]
    result = select_claim_aware_evidence(
        "Theo Nghi dinh 165 2024, tap ket rac thai, tang le, dam cuoi va trong giu phuong tien duoc dung tam long duong, via he nao va bi cam tren duong nao?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )
    assert result.admitted_chunk_ids == tuple(chunk["chunk_id"] for chunk in chunks)


FIRST_ID = "TT-79-2024-BCA::dieu_14::khoan_1::0001"
SECOND_ID = "TT-79-2024-BCA::dieu_15::khoan_2::0002"


def _chunk(chunk_id: str, text: str, *, article: str = "Điều 14", clause: str = "1", rank: int = 1) -> dict:
    return {
        "chunk_id": chunk_id,
        "doc_id": chunk_id.split("::", 1)[0],
        "content_hash": f"sha256:{chunk_id[-4:]}",
        "article_path": {"article": article, "clause": clause},
        "text": text,
        "rank": rank,
    }


def _retrieval(chunks: list[dict]) -> dict:
    return {
        "candidate_pool": [
            {"chunk_id": chunk["chunk_id"], "rank": chunk.get("rank", index), "score": 100.0 - index}
            for index, chunk in enumerate(chunks, start=1)
        ],
        "error": None,
    }


def test_authority_comparison_excludes_procedural_same_role_noise() -> None:
    noise = _chunk(
        "TT-13-2025-BCA-P1::dieu_11::khoan_1::diem_c::0146",
        "Chuyen ket qua vi pham thuoc tham quyen cua Truong Cong an cap xa.",
    )
    commune = _chunk(
        "ND-168-2024::dieu_43::khoan_3::diem_c::0931",
        "Truong Cong an cap xa co quyen tich thu tang vat, phuong tien co gia tri khong vuot qua 5.000.000 dong.",
    )
    district = _chunk(
        "ND-168-2024::dieu_43::khoan_4::diem_d::0936",
        "Truong Cong an cap huyen co quyen tich thu tang vat, phuong tien co gia tri khong vuot qua 30.000.000 dong.",
    )
    chunks = [noise, district, commune]
    retrieval = _retrieval(chunks)
    retrieval["retrieved_chunk_ids"] = [chunk["chunk_id"] for chunk in chunks]
    result = select_claim_aware_evidence(
        "Truong Cong an cap xa hoac cap huyen duoc tich thu tang vat toi da bao nhieu?",
        retrieval,
        chunks,
    )
    assert result.passed is True
    assert set(result.admitted_chunk_ids) == {district["chunk_id"], commune["chunk_id"]}
    assert set(result.claim_support["claim_1"]) == {district["chunk_id"], commune["chunk_id"]}


def test_selector_covers_independent_claims_with_different_chunks() -> None:
    chunks = [
        _chunk(FIRST_ID, "Quy định đăng ký xe trực tuyến lần đầu được thực hiện trên dịch vụ công."),
        _chunk(SECOND_ID, "Trường hợp thông tin không đúng thì chủ xe phải mang xe đến cơ quan đăng ký để kiểm tra.", article="Điều 15", clause="2"),
        _chunk("TT-79-2024-BCA::dieu_99::khoan_1::0999", "Quy tắc chung về xe và giao thông."),
    ]

    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến và phải mang xe đến kiểm tra",
        _retrieval(chunks),
        chunks[:1],
        candidate_pool_chunks=chunks,
    )

    assert result.passed is True
    assert set(result.admitted_chunk_ids) == {FIRST_ID, SECOND_ID}
    assert result.uncovered_claim_ids == ()
    assert set(result.claim_support) == {"claim_1", "claim_2"}
    assert all(result.claim_support[claim_id] for claim_id in ("claim_1", "claim_2"))


def test_selector_recovers_rank_41_when_it_is_the_only_claim_support() -> None:
    distractors = [
        _chunk(
            f"TT-79-2024-BCA::dieu_{index}::khoan_1::{index:04d}",
            "Quy tắc chung về xe và giao thông.",
            article=f"Điều {index}",
            rank=index,
        )
        for index in range(1, 41)
    ]
    expected = _chunk(
        "TT-79-2024-BCA::dieu_26::khoan_2::0041",
        "Gặp sự cố kỹ thuật hoặc bất khả kháng buộc phải dừng xe trong hầm đường bộ.",
        article="Điều 26",
        clause="2",
        rank=41,
    )
    chunks = [*distractors, expected]
    result = select_claim_aware_evidence(
        "Gặp sự cố kỹ thuật hoặc bất khả kháng phải dừng xe trong hầm đường bộ",
        _retrieval(chunks),
        chunks[:10],
        candidate_pool_chunks=chunks,
    )

    assert result.passed is True
    assert result.admitted_chunk_ids == (expected["chunk_id"],)


def test_metadata_only_match_is_not_claim_support() -> None:
    chunk = _chunk(
        FIRST_ID,
        "Quy tắc chung về xe.",
    )
    chunk["title"] = "Đăng ký xe trực tuyến"
    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert result.reason_code == "claim_coverage_missing"
    assessment = result.assessments[0]
    assert assessment.body_support is False
    assert "metadata_only_support" in assessment.reason_codes


def test_enriched_metadata_does_not_count_as_body_support() -> None:
    chunk = _chunk(FIRST_ID, "Quy tắc chung về xe.")
    chunk["enriched_text"] = "Đăng ký xe trực tuyến"
    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert result.reason_code == "claim_coverage_missing"


def test_article_number_is_location_not_numeric_constraint() -> None:
    chunk = _chunk(
        FIRST_ID,
        "Thời hạn giấy phép là 3 năm theo quy định.",
        article="Điều 14",
    )
    result = select_claim_aware_evidence(
        "Điều 14 thời hạn 03 năm",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is True
    assert result.admitted_chunk_ids == (FIRST_ID,)


def test_exact_location_does_not_match_adjacent_article() -> None:
    chunk = _chunk(
        FIRST_ID,
        "Đăng ký xe trực tuyến được thực hiện trên dịch vụ công.",
        article="Điều 14",
    )
    result = select_claim_aware_evidence(
        "Điều 1 đăng ký xe trực tuyến",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert "legal_location_mismatch" in result.assessments[0].reason_codes


def test_polarity_conflict_is_not_support() -> None:
    chunk = _chunk(
        FIRST_ID,
        "Người điều khiển đội mũ bảo hiểm đúng quy định.",
    )
    result = select_claim_aware_evidence(
        "Xe máy không đội mũ bảo hiểm bị xử phạt",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert "polarity_mismatch" in result.assessments[0].reason_codes


def test_ineligible_chunk_is_never_returned_as_admitted() -> None:
    chunk = _chunk(FIRST_ID, "Đăng ký xe trực tuyến được thực hiện.")
    chunk["doc_id"] = "unofficial-document"
    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến",
        _retrieval([chunk]),
        [chunk],
    )

    assert result.passed is False
    assert result.admitted_chunk_ids == ()
    assert result.reason_code == "official_legal_location_missing"


def test_candidate_pool_limit_fails_closed() -> None:
    chunks = [
        _chunk(
            f"TT-79-2024-BCA::dieu_{index}::khoan_1::{index:04d}",
            "Đăng ký xe trực tuyến được thực hiện trên dịch vụ công.",
            article=f"Điều {index}",
            rank=index,
        )
        for index in range(1, 52)
    ]
    result = select_claim_aware_evidence(
        "Đăng ký xe trực tuyến",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )

    assert result.passed is False
    assert result.reason_code == "candidate_pool_contract_violation"


def test_selector_is_deterministic_when_candidate_pool_order_changes() -> None:
    chunks = [
        _chunk(FIRST_ID, "Quy định đăng ký xe trực tuyến lần đầu được thực hiện trên dịch vụ công.", rank=2),
        _chunk(SECOND_ID, "Quy định đăng ký xe trực tuyến lần đầu được thực hiện trên dịch vụ công.", article="Điều 15", clause="2", rank=2),
    ]
    query = "Đăng ký xe trực tuyến"
    first = select_claim_aware_evidence(query, _retrieval(chunks), chunks, candidate_pool_chunks=chunks)
    second = select_claim_aware_evidence(query, _retrieval(chunks), chunks, candidate_pool_chunks=list(reversed(chunks)))

    assert first.as_dict() == second.as_dict()


def test_selector_keeps_complete_vehicle_registration_dossier_article() -> None:
    chunks = [
        _chunk("TT-79-2024-BCA::dieu_8::0059", "Điều 8. Hồ sơ cấp mới chứng nhận đăng ký xe, biển số xe gồm các giấy tờ sau", article="Điều 8", rank=1),
        _chunk("TT-79-2024-BCA::dieu_8::khoan_1::0060", "Giấy khai đăng ký xe. Giấy tờ của chủ xe.", article="Điều 8", rank=2),
        _chunk("TT-79-2024-BCA::dieu_8::khoan_3::0061", "Chứng nhận nguồn gốc xe.", article="Điều 8", rank=3),
        _chunk("TT-79-2024-BCA::dieu_8::khoan_4::0062", "Chứng nhận quyền sở hữu hợp pháp.", article="Điều 8", rank=4),
        _chunk("TT-79-2024-BCA::dieu_8::khoan_5::0063", "Chứng từ hoàn thành nghĩa vụ tài chính.", article="Điều 8", rank=5),
        _chunk("TT-79-2024-BCA::dieu_14::khoan_2::0999", "Đăng ký xe mới qua dịch vụ công.", article="Điều 14", rank=6),
    ]

    result = select_claim_aware_evidence(
        "Đăng ký xe mới cần những hồ sơ gì?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )

    assert result.passed is True
    assert result.reason_code == "reviewed_article_bundle_satisfied"
    assert result.admitted_chunk_ids == tuple(chunk["chunk_id"] for chunk in chunks[:5])
    assert result.claim_support["claim_1"] == result.admitted_chunk_ids


def test_selector_keeps_complete_periodic_inspection_dossier_article() -> None:
    chunks = [
        _chunk("TT-47-2024-BGTVT::dieu_8::0048", "Điều 8. Hồ sơ đề nghị kiểm định định kỳ gồm giấy tờ phải nộp và xuất trình", article="Điều 8", rank=1),
        _chunk("TT-47-2024-BGTVT::dieu_8::khoan_1::diem_a::0049", "Giấy tờ phải nộp: văn bản đề nghị kiểm định ngoài cơ sở đăng kiểm nếu có đề nghị.", article="Điều 8", rank=2),
        _chunk("TT-47-2024-BGTVT::dieu_8::khoan_1::diem_b::0050", "Bản chà số khung, số động cơ đối với xe có thay đổi.", article="Điều 8", rank=3),
        _chunk("TT-47-2024-BGTVT::dieu_8::khoan_2::diem_a::0051", "Giấy tờ phải xuất trình: giấy tờ về đăng ký xe.", article="Điều 8", rank=4),
    ]

    result = select_claim_aware_evidence(
        "Ô tô đi đăng kiểm cần chuẩn bị giấy tờ gì?",
        _retrieval(chunks),
        chunks,
        candidate_pool_chunks=chunks,
    )

    assert result.passed is True
    assert result.reason_code == "reviewed_article_bundle_satisfied"
    assert result.admitted_chunk_ids == tuple(chunk["chunk_id"] for chunk in chunks)
    assert result.claim_support["claim_1"] == result.admitted_chunk_ids
