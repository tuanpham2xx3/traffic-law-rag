import json
from pathlib import Path

from research.source_provenance import SourcePaths, file_sha256, load_source_provenance


def write_fixture(tmp_path: Path) -> SourcePaths:
    manifest = tmp_path / "manifest.yaml"
    chunks = tmp_path / "chunks.jsonl"
    lookup = tmp_path / "lookup.json"
    bm25 = tmp_path / "bm25.json"
    validity = tmp_path / "validity.yaml"
    manifest.write_text(
        "\n".join(
            [
                "entries:",
                "  - doc_id: DOC-1",
                "    relative_path: raw/doc-1.pdf",
                "    official_symbol: 1/2026/TT-X",
                "    title: Test document",
                "    issuer: Test issuer",
                "    status: active",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    chunk = {
        "chunk_id": "DOC-1::dieu_1::0001",
        "doc_id": "DOC-1",
        "title": "Chunk title",
        "text": "Article 1 text",
        "enriched_text": "DOC-1 | Article 1 text",
        "article_path": {"article": "Dieu 1", "clause": None},
        "heading_chain": ["Dieu 1"],
        "source_md": "preprocessed/doc-1.md",
        "content_hash": "sha256:abc",
    }
    chunks.write_text(json.dumps(chunk, ensure_ascii=True) + "\n", encoding="utf-8")
    lookup.write_text("{}", encoding="utf-8")
    bm25.write_text("{}", encoding="utf-8")
    validity.write_text(
        "\n".join(
            [
                "documents:",
                "  DOC-1:",
                "    effective_date: '2026-01-01'",
                "    source_chunk_ids:",
                "      - DOC-1::dieu_1::0001",
                "chunks:",
                "  DOC-1::dieu_1::0001:",
                "    validity_note: Verified from Article 1.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return SourcePaths(manifest=manifest, chunks=chunks, lookup=lookup, bm25=bm25, validity_overrides=validity)


def test_file_sha256_is_deterministic(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text("abc", encoding="utf-8")

    assert file_sha256(path) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert file_sha256(tmp_path / "missing.txt") is None


def test_load_source_provenance_merges_manifest_validity_and_fingerprints(tmp_path):
    paths = write_fixture(tmp_path)

    index = load_source_provenance(paths)
    row = index.require("DOC-1::dieu_1::0001")

    assert row["chunk_id"] == "DOC-1::dieu_1::0001"
    assert row["doc_id"] == "DOC-1"
    assert row["issuer"] == "Test issuer"
    assert row["source_path"] == "preprocessed/doc-1.md"
    assert row["validity"]["effective_date"] == "2026-01-01"
    assert row["validity"]["validity_note"] == "Verified from Article 1."
    assert set(row["fingerprints"]) == {
        "corpus_manifest_sha256",
        "chunks_sha256",
        "lookup_sha256",
        "bm25_sha256",
        "validity_overrides_sha256",
    }
    assert all(value and len(value) == 64 for value in row["fingerprints"].values())


def test_context_requires_known_chunk_ids(tmp_path):
    paths = write_fixture(tmp_path)
    index = load_source_provenance(paths)

    assert index.context(["DOC-1::dieu_1::0001"])[0]["title"] == "Chunk title"
    try:
        index.require("missing")
    except KeyError as exc:
        assert str(exc).strip("'") == "missing"
    else:
        raise AssertionError("missing chunk should raise")
