from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
V10 = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value, flags=re.S)
    return re.sub(r"\s+", " ", value).strip()


manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
for name, digest in manifest["inputs"].items():
    path = Path(name) if Path(name).is_absolute() else ROOT / name
    assert path.is_file() and sha(path) == digest, f"input hash mismatch: {path}"
for name, digest in manifest["outputs"].items():
    path = HERE / name
    assert path.is_file() and sha(path) == digest, f"output hash mismatch: {path}"

packets = [json.loads(line) for line in (V10 / "packets.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
selected = [p for p in packets if p["batch"] in range(25)]
expected_units = {u["id"]: (b, u) for p in selected for b in p["bodies"] for u in b["units"]}
expected_bodies = {b["id"]: b for p in selected for b in p["bodies"]}
review = json.loads((HERE / "batches-000-024-review.json").read_text(encoding="utf-8"))
progress = json.loads((HERE / "root-progress-audit-v1.json").read_text(encoding="utf-8"))
assert review["batches"] == list(range(25))
assert len(selected) == 25
assert len(review["units"]) == len(expected_units) == 154
assert len(review["bodies"]) == len(expected_bodies) == 150
assert {x["unit_id"] for x in review["units"]} == set(expected_units)
assert {x["body_id"] for x in review["bodies"]} == set(expected_bodies)

unsupported_ids = {"d9a271385a81d893ab285c605ac9951cc5026f44", "d6b759833ce131085769861f282624486ae2cda3", "5e83adc94567f33a4214001daa1e259765923fbf"}
pdf_checks = {
    "33c24d2a71a122a407b7c147cfe573dd663e04fd": (23, "tấm phản quang"),
    "655f22c79a6b8d939aad6d325380963f81b8bfbf": (33, "Kể từ ngày Nghị định này có hiệu lực thi hành"),
    "82d81dc2998fd03729e218b2e5261c61a3a608b7": (1, "quy định chi tiết Điều 37 và Điều 38"),
    "447778ef435dcd1051aeab6166eb8cc739397e5e": (4, "phải được lập thành văn bản"),
    "6f95ee90dee3f07d6836ec1c47f1c75501f4da9e": (5, "được tính bằng 8% giá khởi điểm"),
    "e08d70ca8e623d795a0a7253f3bff1f234e1fb8c": (5, "10 (mười) nghìn đồng"),
    "d9771bb46ba91c219909be44e90b6317c9786d98": (5, "Bộ trưởng Bộ Công an phê duyệt"),
    "fefae34088ae831fb9282dee543bb64c37dfcbb6": (5, "Danh sách biển số xe đưa ra đấu giá"),
}
seen_pdf_checks = set()
for row in review["units"]:
    body, unit = expected_units[row["unit_id"]]
    assert row["body_id"] == body["id"] and row["body_sha256"] == body["body_sha256"]
    assert row["fact"] == unit["fact"]
    assert row["fact_sha256"] == hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest()
    assert row["verdict"] in {"supported", "unsupported"} and row["train_admitted"] is False and row["dataset_promotion"] is False
    assert row["verdict"] == ("unsupported" if row["unit_id"] in unsupported_ids else "supported")
    direct = row["direct_evidence"]
    direct_path = Path(direct["source_md"])
    direct_text = direct_path.read_text(encoding="utf-8")
    assert direct.get("quotes") and not direct.get("quote"), row["unit_id"]
    assert all(norm(q) and norm(q) in norm(direct_text) for q in direct["quotes"]), row["unit_id"]
    pdf_evidence = row.get("official_pdf_evidence")
    if row["unit_id"] in pdf_checks:
        page, phrase = pdf_checks[row["unit_id"]]
        assert pdf_evidence and pdf_evidence["page"] == page and phrase in pdf_evidence["quote"]
        pdf_path = Path(pdf_evidence["source_pdf"])
        assert pdf_path.is_file() and sha(pdf_path) == pdf_evidence["pdf_sha256"]
        assert manifest["inputs"][str(pdf_path)] == pdf_evidence["pdf_sha256"]
        seen_pdf_checks.add(row["unit_id"])
    else:
        assert pdf_evidence is None
    for dep in row["dependency_evidence"]:
        dep_path = Path(dep["source_md"])
        dep_source = norm(dep_path.read_text(encoding="utf-8"))
        assert norm(dep["quote"]) in dep_source
        if dep.get("context_quote"):
            assert norm(dep["context_quote"]) in dep_source

for row in review["bodies"]:
    body = expected_bodies[row["body_id"]]
    assert row["body_sha256"] == body["body_sha256"]
    assert row["train_admitted"] is False
    if row["body_id"] == "ND-151-2024::dieu_11::coverage_batch_1|sourcebody:7323357c87fe9548401461de":
        assert row["verdict"] == "excluded_dependency"
    if row["body_id"] in {
        "LAW-TTATGTDB-2024::dieu_83::coverage_batch_2|sourcebody:039cd98659a7535b396666c0",
        "ND-151-2024::dieu_11::coverage_batch_2|sourcebody:ed9fad9c38e73cbb2ab1003d",
        "ND-151-2024::dieu_11::coverage_batch_2|sourcebody:e1b0f477c2063f13270eeb4e",
    }:
        assert row["verdict"] == "gap"

cov = progress["coverage"]
expected = {"bounded_units": 613, "supported_units": 180, "unsupported": 4, "reviewed_units": 186, "unreviewed_units": 427, "complete_local_bodies": 167, "gap_bodies": 4, "excluded_bodies": 4, "excluded_dependency_bodies": 2, "unresolved_bodies": 1, "unreviewed_bodies": 377}
for key, value in expected.items():
    assert cov[key] == value, (key, cov[key], value)
assert cov["whole_corpus_denominator_verified"] is False
assert cov["train_admitted"] is False and cov["promotion"] is False
assert manifest["provider_calls"] == 0 and manifest["train_admitted"] is False
assert {row["unit_id"] for row in review["units"] if row["verdict"] == "unsupported"} == unsupported_ids
assert review["unit_verdicts"] == {"supported": 151, "unsupported": 3}
assert review["body_verdicts"] == {"complete_local": 142, "gap": 4, "excluded_locator": 2, "excluded_dependency": 2}
assert seen_pdf_checks == set(pdf_checks)
assert any("The ND-156-2024 source Markdown is an unapproved OCR overlay" in item for item in review["limitations"])
print(json.dumps({"gate": "PASS_HASH_IDS_FRAGMENT_QUOTES_PDF_HASH_DEPENDENCIES_PROGRESS", "batches": 25, "units": len(review["units"]), "bodies": len(review["bodies"]), "supported_total": cov["supported_units"], "unsupported_total": cov["unsupported"], "unreviewed_total": cov["unreviewed_units"], "reviewed_percent": cov["reviewed_percent_of_bounded_units"], "train_admitted": False, "provider_calls": 0}, ensure_ascii=False))

