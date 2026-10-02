from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "eval"
sys.path.insert(0, str(TOOLS))
MODULE_PATH = TOOLS / "score_live_playwright_gold.py"
SPEC = importlib.util.spec_from_file_location("live_gold_score", MODULE_PATH)
assert SPEC and SPEC.loader
SCORER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCORER)


def test_legal_unit_id_ignores_only_build_suffix_and_law_part() -> None:
    assert SCORER._legal_unit_id("TT-65-2024-BCA::dieu_10::0051") == "TT-65-2024-BCA::dieu_10"
    assert SCORER._legal_unit_id("LAW-TTATGTDB-2024-P2::dieu_88::khoan_1::0618") == (
        "LAW-TTATGTDB-2024::dieu_88::khoan_1"
    )


def test_citation_metrics_accept_same_legal_unit_across_corpus_builds() -> None:
    case = {
        "expected_citations": [
            "TT-79-2024-BCA::dieu_39::khoan_7::0324",
            "LAW-TTATGTDB-2024::dieu_88::khoan_2::0619",
        ]
    }
    recall, precision = SCORER._citation_metrics(
        case,
        [
            "TT-79-2024-BCA::dieu_39::khoan_7::0344",
            "LAW-TTATGTDB-2024-P2::dieu_88::khoan_1::0618",
        ],
    )
    assert recall == 0.5
    assert precision == 0.5


def test_citation_metrics_do_not_alias_different_clause_or_point() -> None:
    case = {"expected_citations": ["LAW-X::dieu_14::khoan_3::0153"]}
    assert SCORER._citation_metrics(case, ["LAW-X::dieu_14::khoan_4::0154"]) == (0.0, 0.0)
