from tools.data.freeze_train431_nested_subsets import build


def test_safe_train431_subsets_are_nested_and_exclude_quarantine():
    stages = build()
    counts = {name: len(payload["questions.jsonl"]) for name, payload in stages.items()}
    assert counts == {"S150": 150, "S300": 300, "S431": 431}
    ids = {name: {row["id"] for row in payload["questions.jsonl"]} for name, payload in stages.items()}
    assert ids["S150"] < ids["S300"] < ids["S431"]
    assert "next50-026" not in ids["S431"]
    for name, payload in stages.items():
        qids = ids[name]
        pairs = payload["train-pairs.jsonl"]
        assert all(pair["query_id"] in qids for pair in pairs)
        assert sum(pair["label"] == 1.0 for pair in pairs) == len(qids)

