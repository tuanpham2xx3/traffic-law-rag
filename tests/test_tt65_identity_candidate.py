import copy
import json
from pathlib import Path

import pytest

from tools.eval import tt65_identity_candidate as candidate

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl"
AUDIT = ROOT / "reports/v83-quality-improvement/tt65-structure-audit-v1/audit.json"
PDF = ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-65-2024-BCA.pdf"
PRIOR = ROOT / "reports/v83-quality-improvement/tt65-heading-candidate-v1/corpus_v1_chunks.candidate.jsonl"


@pytest.fixture(scope="module")
def records():
    return ([json.loads(x) for x in CORPUS.read_text(encoding="utf-8").splitlines()],
            [json.loads(x) for x in PRIOR.read_text(encoding="utf-8").splitlines()])


def test_exact_reconstruction_and_unrelated_records(records):
    proof = candidate.prove_split(*records, candidate.NEW_ID)
    assert proof["unrelated_records_equal"] == 5611
    assert proof["body_reconstructed_exactly"]
    assert proof["reconstructed_body_sha256"] == candidate.split.PARENT_SHA256
    assert proof["record_equality_not_jsonl_byte_equality"]


def test_create_only_full_chain_matches_prior(tmp_path):
    original = CORPUS.read_bytes()
    manifest = candidate.build(CORPUS, AUDIT, tmp_path / "new", PDF, PRIOR)
    assert manifest["candidate_corpus_sha256"] == candidate.PRIOR_CANDIDATE_SHA
    assert manifest["matches_prior_candidate_bytes"]
    assert not manifest["promoted"] and not manifest["canonical_aliases_installed"]
    assert manifest["historical_gold_id_0028_is_not_an_alias"]
    assert manifest["migration"][0]["destinations"][1]["id"] == candidate.NEW_ID
    assert CORPUS.read_bytes() == original
    with pytest.raises(ValueError, match="already_exists"):
        candidate.build(CORPUS, AUDIT, tmp_path / "new", PDF, PRIOR)


@pytest.mark.parametrize("source", ["audit", "prior"])
def test_drift_is_rejected_before_publication(tmp_path, source):
    changed = tmp_path / "changed"
    changed.write_bytes(b"modified")
    with pytest.raises(ValueError, match="wrong_frozen|wrong_prior"):
        candidate.build(CORPUS, changed if source == "audit" else AUDIT, tmp_path / "new", PDF,
                        changed if source == "prior" else PRIOR)
    assert not (tmp_path / "new").exists()


@pytest.mark.parametrize("mutation", ["body", "unrelated", "validity", "locator", "page", "duplicate", "id0028"])
def test_proof_rejects_hidden_changes(records, mutation):
    original, rows = records[0], copy.deepcopy(records[1])
    new = next(x for x in rows if x["chunk_id"] == candidate.NEW_ID)
    if mutation == "body":
        new["text"] += "changed"
    elif mutation == "unrelated":
        rows[0]["text"] += "changed"
    elif mutation == "validity":
        new["effective_date"] = "invented"
    elif mutation == "locator":
        new["article_path"]["clause"] = "3"
    elif mutation == "page":
        new["page_start"] = 3
    elif mutation == "duplicate":
        rows.append(copy.deepcopy(rows[0]))
    else:
        new["chunk_id"] = "TT-65-2024-BCA::dieu_6::khoan_4::0028"
    with pytest.raises(ValueError):
        candidate.prove_split(original, rows, candidate.NEW_ID)
