from traffic_corpus.validity_migration import build_chunk_mapping, extend_mapping_for_metadata_ids, migrate_metadata


def test_migration_resolves_metadata_ids_that_already_exist_in_new_chunks():
    new_chunks = [
        {"chunk_id": "DOC::dieu_1::0001", "doc_id": "DOC", "text": "target"},
        {"chunk_id": "DOC::dieu_9::0100", "doc_id": "DOC", "text": "effective date evidence"},
    ]
    metadata = {
        "documents": {
            "DOC": {
                "effective_date": "2025-01-01",
                "effective_date_verified": True,
                "source_chunk_ids": ["DOC::dieu_9::0100"],
                "official_source_refs": ["https://example.invalid/doc"],
                "repeals": [{"doc_id": "OLD", "source_chunk_id": "DOC::dieu_9::0100"}],
            }
        },
        "provisions": {},
        "chunks": {
            "DOC::dieu_1::0001": {
                "effective_date": "2026-01-01",
                "effective_date_verified": True,
                "source_chunk_ids": ["DOC::dieu_9::0100"],
                "official_source_refs": ["https://example.invalid/doc"],
                "validity_note": "Delayed provision.",
            }
        },
    }

    mapping = extend_mapping_for_metadata_ids(build_chunk_mapping([], new_chunks), metadata, new_chunks)
    migrated, report = migrate_metadata(metadata, mapping, new_chunks)

    assert report["validate_validity_references"] == "pass"
    assert not report["reference_issues"]
    assert migrated["documents"]["DOC"]["repeals"][0]["source_chunk_id"] == "DOC::dieu_9::0100"
    assert "DOC::dieu_1::0001" in migrated["chunks"]


def test_migration_skips_chunk_override_without_safe_new_target():
    new_chunks = [
        {"chunk_id": "DOC::dieu_1::0001", "doc_id": "DOC", "text": "target"},
        {"chunk_id": "DOC::dieu_9::0100", "doc_id": "DOC", "text": "effective date evidence"},
    ]
    metadata = {
        "documents": {
            "DOC": {
                "effective_date": "2025-01-01",
                "effective_date_verified": True,
                "source_chunk_ids": ["DOC::dieu_9::0100"],
                "official_source_refs": ["https://example.invalid/doc"],
            }
        },
        "provisions": {},
        "chunks": {
            "DOC::dieu_2::khoan_1::0004": {
                "effective_date": "2026-01-01",
                "effective_date_verified": True,
                "source_chunk_ids": ["DOC::dieu_9::0100"],
                "official_source_refs": ["https://example.invalid/doc"],
                "validity_note": "Cannot be mapped safely.",
            }
        },
    }

    mapping = extend_mapping_for_metadata_ids(build_chunk_mapping([], new_chunks), metadata, new_chunks)
    migrated, report = migrate_metadata(metadata, mapping, new_chunks)

    assert report["validate_validity_references"] == "pass"
    assert report["chunk_overrides_migrated_total"] == 0
    assert report["chunk_overrides_skipped"][0]["metadata_key"] == "DOC::dieu_2::khoan_1::0004"
    assert migrated["chunks"] == {}


def test_manual_map_migrates_reviewed_split_chunk_id():
    new_chunks = [
        {"chunk_id": "DOC::dieu_1::0001", "doc_id": "DOC", "text": "merged target"},
        {"chunk_id": "DOC::dieu_9::0100", "doc_id": "DOC", "text": "effective date evidence"},
    ]
    metadata = {
        "documents": {
            "DOC": {
                "effective_date": "2025-01-01",
                "effective_date_verified": True,
                "source_chunk_ids": ["DOC::dieu_9::0100"],
                "official_source_refs": ["https://example.invalid/doc"],
            }
        },
        "provisions": {},
        "chunks": {
            "DOC::dieu_2::khoan_1::diem_a::0004": {
                "effective_date": "2026-01-01",
                "effective_date_verified": True,
                "source_chunk_ids": ["DOC::dieu_9::0100"],
                "official_source_refs": ["https://example.invalid/doc"],
                "validity_note": "Manually reviewed split provision.",
            }
        },
    }
    manual_map = {
        "DOC::dieu_2::khoan_1::diem_a::0004": {
            "new_chunk_id": "DOC::dieu_1::0001",
            "reason": "reviewed",
        }
    }

    mapping = extend_mapping_for_metadata_ids(build_chunk_mapping([], new_chunks), metadata, new_chunks, manual_map)
    migrated, report = migrate_metadata(metadata, mapping, new_chunks)

    assert report["manual_mappings_total"] == 1
    assert report["chunk_overrides_migrated_total"] == 1
    assert "DOC::dieu_1::0001" in migrated["chunks"]
