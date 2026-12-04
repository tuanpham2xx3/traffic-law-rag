"""Serialize root's explicit review of the pinned 400 validation candidates.

This is a review receipt transcription, not a classifier. It refuses any pool
other than the exact packet actually read by the reviewer.
"""
import hashlib
import json

from tools.data.all33_answer_units import ROOT

FLOW = ROOT / "reports/train432-ready-to-train-v1"
POOL = FLOW / "04-replacement-pools-v1/pools.jsonl"
EXPECTED_POOL_SHA256 = "fb5bf32cf398fca084808d706a8460de36ad4fa4c08d116b9bc25285010c15a6"
POSITIVE = {
    "01": "ND-158-2024-PART1::dieu_75::khoan_1::diem_e::0750",
    "02": "ND-168-2024::dieu_9::khoan_1::diem_m::0283",
    "03": "ND-168-2024::dieu_9::khoan_1::diem_o::0285",
    "04": "ND-168-2024::dieu_9::khoan_1::diem_h::0279",
    "05": "ND-168-2024::dieu_9::khoan_1::diem_g::0278",
    "06": "ND-158-2024-PART1::dieu_75::khoan_1::diem_i::0753",
    "07": "ND-168-2024::dieu_9::khoan_3::diem_b::0293",
    "08": "TT-73-2024-BCA::dieu_27::khoan_2::0183",
}
REASONS = {
    "01": ("The supplier lead-in and point e visibly require the entire transaction history and minimum02years.", "No whole transaction-history/minimum02year retention rule. Other storage periods, licensing duties, software services or road-connection requirements are different facts."),
    "02": ("The visible point m explicitly combines stopping a mobile-stall pushcart on the road with obstruction of traffic.", "No stopped-pushcart/mobile-stall/traffic-obstruction condition; vehicle documents, abnormal-load permits, parking or inspection violations are different acts."),
    "03": ("Point o explicitly states the overcrowding exception for carrying a sick person for emergency care on the specified cycles.", "No emergency-care exception to cycle passenger overcapacity. Helmet exceptions, child passenger counts, wheel riding and other offences do not entail that mapping."),
    "04": ("Point h visibly states all three requested bicycle/cyclomotor umbrella, hand-held-device and umbrella-passenger acts.", "Does not establish any requested actor-qualified point-h act; similar device/umbrella rules for motor vehicles or enforcement procedures have different conditions."),
    "05": ("Point g explicitly maps cycles to at least03abreast and other rudimentary vehicles to at least02abreast.", "No actor-qualified abreast threshold. Passenger capacity, one-wheel riding, right-of-way, cargo and simulation-table numbers do not supply it."),
    "06": ("Supplier lead-in plus point i visibly give both stopped/multiple-actions and moving/single-button receiving-trip conditions.", "No stop/move-dependent app interaction rule; app responsibilities, route scheduling, onboard equipment and permit changes do not state the two requested mappings."),
    "07": ("Point b explicitly maps bicycle/cyclomotor to one wheel and cyclo to two wheels.", "No bicycle/cyclomotor-one-wheel and cyclo-two-wheel mapping. Similar motorcycle wheel rules, general cross-references, driving simulations and injury tables are different facts."),
    "08": ("Clause2 visibly lists force/count, time, route/area and specific responsibilities/tasks of both forces. The isolated page number29 does not change the list.", "No required-content list for this mobilisation decision/plan. Covert patrol plans, who drafts/authorises plans, situation reports, auction plans and road planning are distinct obligations."),
}


def main() -> None:
    if hashlib.sha256(POOL.read_bytes()).hexdigest() != EXPECTED_POOL_SHA256:
        raise ValueError("reviewed_pool_changed")
    pools = [json.loads(line) for line in POOL.read_text(encoding="utf-8").splitlines() if line.strip()]
    out = FLOW / "04-pool-reviews-v1/reviewer-validation.jsonl"
    if out.exists():
        raise FileExistsError(f"immutable_review_exists:{out}")
    reviews = []
    for q in pools:
        if q["split"] != "validation":
            continue
        suffix = q["query_id"].rsplit("-", 1)[-1]
        if POSITIVE[suffix] not in {c["chunk_id"] for c in q["candidates"]}:
            raise ValueError("reviewed_positive_not_in_pool")
        for c in q["candidates"]:
            positive = c["chunk_id"] == POSITIVE[suffix]
            verdict = "SUPPORTS_ALL" if positive else "ZERO_FACT"
            touched = list(range(len(q["required_facts"]))) if positive else []
            complete = list(touched)
            reason = REASONS[suffix][0 if positive else 1]
            if suffix == "04" and c["chunk_id"] == "ND-168-2024::dieu_12::khoan_1::0322":
                verdict, touched, complete = "SUPPORTS_PARTIAL", [2], []
                reason = "Same cycle passenger using an umbrella is visible, but Article12 addresses that passenger, not the Article9 driver's act of carrying that person; the complete driver-qualified fact is not established."
            if suffix == "03" and c["chunk_id"] == "ND-168-2024::dieu_9::khoan_4::diem_dd::0300":
                reason = "Emergency care is a helmet exception here; it does not establish the passenger-overcapacity exception asked in this question."
            if suffix == "08" and c["chunk_id"] == "TT-73-2024-BCA::dieu_7::khoan_3::diem_a::0043":
                reason = "The list concerns a public/covert combined patrol plan, not the mobilisation decision/plan under Article27. Matching time/routes does not transfer the obligation."
            reviews.append({"query_id": q["query_id"], "candidate_chunk_id": c["chunk_id"], "passage_sha256": c["passage_sha256"], "pair_tokens": c["pair_tokens"], "verdict": verdict, "supported_fact_indices": touched, "fully_supported_fact_indices": complete, "reason": reason, "reviewer": "Codex /root", "reviewed_pool_sha256": EXPECTED_POOL_SHA256})
    if len(reviews) != 400:
        raise ValueError("validation_review_not400")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in reviews), encoding="utf-8")
    print(json.dumps({"reviewed_pairs": len(reviews), "reviewer": "Codex /root", "provider_calls": 0}))


if __name__ == "__main__":
    main()
