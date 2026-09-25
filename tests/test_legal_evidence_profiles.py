import json
from pathlib import Path

from traffic_rag.query_understanding.legal_evidence_profiles import (
    PROFILES,
    profile_citation_issue,
    resolve_evidence_profile,
)
from traffic_rag.query_understanding.rf15_planner import plan_situation
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER, RuntimeRetriever, RuntimeRetrieverConfig


def test_reviewed_profiles_have_unique_ids_and_target_citations() -> None:
    assert len({profile.profile_id for profile in PROFILES}) == len(PROFILES)
    assert all(profile.target_chunk_ids for profile in PROFILES)


def test_reviewed_profile_targets_exist_in_current_corpus_release() -> None:
    chunks_path = Path("data/laws/runtime/corpus/releases/corpus-v2-20260923-final/corpus_v1_chunks.jsonl")
    available = {
        json.loads(line)["chunk_id"]
        for line in chunks_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    missing = {
        target
        for profile in PROFILES
        for target in profile.target_chunk_ids
        if target not in available
    }
    assert missing == set()


def test_vehicle_profile_requires_the_correct_approved_target() -> None:
    profile = resolve_evidence_profile("traffic_light_violation", "car", "o to vuot den do")
    assert profile is not None
    assert profile.profile_id == "traffic_light_car"
    assert profile_citation_issue(profile.profile_id, ["ND-168-2024::dieu_8::khoan_7::diem_c::0218"])
    assert profile_citation_issue(profile.profile_id, list(profile.target_chunk_ids)) is None


def test_profile_accepts_same_legal_location_after_corpus_rebuild() -> None:
    profile = resolve_evidence_profile("over_passenger_limit", "motorcycle", "xe may cho qua so nguoi")
    assert profile is not None
    assert profile_citation_issue(
        profile.profile_id,
        ["ND-168-2024::dieu_7::khoan_3::diem_b::0172"],
    ) is None
    assert profile_citation_issue(
        profile.profile_id,
        ["ND-168-2024::dieu_7::khoan_3::diem_a::0171"],
    ) == "branch_wrong_evidence_profile"


def test_conditional_profiles_do_not_guess_missing_or_wrong_bands() -> None:
    assert resolve_evidence_profile("speeding", "motorcycle", "xe may vuot toc do 20 km/h") is None
    assert resolve_evidence_profile("speeding", "motorcycle", "xe may vuot toc do 21 km/h").profile_id == "speeding_motorcycle_over_20"
    assert resolve_evidence_profile("alcohol_violation", "car", "o to nong do con 0.5 mg/100mL mau") is None
    assert resolve_evidence_profile("alcohol_violation", "car", "o to nong do con 0.5 mg/L khi tho").profile_id == "alcohol_car_high"


def test_colloquial_vehicle_actions_resolve_only_their_reviewed_profiles() -> None:
    assert resolve_evidence_profile("vehicle_law", "motorcycle", "boc dau xe may phat may").profile_id == "one_wheel_motorcycle"
    assert resolve_evidence_profile("vehicle_law", "motorcycle", "dieu khien xe chay bang mot banh").profile_id == "one_wheel_motorcycle"
    assert resolve_evidence_profile("vehicle_law", "motorcycle", "lang lach xe may phat sao").profile_id == "weaving_motorcycle"
    assert resolve_evidence_profile("vehicle_law", "motorcycle", "danh vong tren duong").profile_id == "weaving_motorcycle"


def test_rf15_attaches_profile_only_when_the_branch_is_reviewed() -> None:
    red_light = plan_situation("vuot den do bi phat sao")
    assert [scenario.evidence_profile_id for scenario in red_light.scenarios] == ["traffic_light_car", "traffic_light_motorcycle"]
    speeding = plan_situation("vuot toc do 12 km/h phat sao")
    assert [scenario.evidence_profile_id for scenario in speeding.scenarios] == ["speeding_car_10_20", None]


def test_safe_retriever_exposes_profile_and_forces_its_target_chunk(tmp_path) -> None:
    target = "ND-168-2024::dieu_7::khoan_3::diem_a::0171"
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text(
        '\n'.join((
            '{"chunk_id":"%s","doc_id":"ND-168-2024","title":"ND 168","text":"xe may khong bat xi nhan khi re"}' % target,
            '{"chunk_id":"other","doc_id":"ND-168-2024","title":"ND 168","text":"noi dung khac"}',
        )) + '\n',
        encoding="utf-8",
    )
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(variant=RETRIEVER_BM25_SAFE_ROUTER, chunks_path=chunks_path, top_k=2))

    result = retriever.retrieve("xe may khong bat xi nhan khi re bi phat sao")

    assert result["filters"]["evidence_profile_id"] == "turn_signal_motorcycle"
    assert result["filters"]["target_chunk_ids"] == [target]
    assert result["retrieved_chunk_ids"][0] == target
