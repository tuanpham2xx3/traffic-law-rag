import json
from pathlib import Path

import yaml


REPLACEMENT = "gqv2_new_dev_024_car_speeding_10_to_20_kmh_penalty"
OLD = "gqv2_new_dev_024_expired_license_one_year_fine"
CITATION = "ND-168-2024::dieu_6::khoan_5::diem_dd::0095"


def test_p4_replacement_preserves_legacy_alias_and_source_contract():
    cases = yaml.safe_load(Path("evals/gold/dev.yaml").read_text(encoding="utf-8"))["cases"]
    case = next(item for item in cases if item.get("id") == REPLACEMENT)
    assert case["aliases"] == [OLD]
    assert case["intent_id"] == "car_speeding_10_to_20_kmh_penalty"
    assert case["relevant_chunk_ids"] == [CITATION]
    assert case["expected_citations"] == [CITATION]


def test_p4_replacement_artifact_matches_canonical_case():
    artifact = json.loads(Path("reports/production-candidate-20261010/P4/gqv2_new_dev_024_gold_replacement.json").read_text(encoding="utf-8"))
    assert artifact["replacement_id"] == REPLACEMENT
    assert artifact["aliases"] == [OLD]
    assert artifact["expected_citations"] == [CITATION]
