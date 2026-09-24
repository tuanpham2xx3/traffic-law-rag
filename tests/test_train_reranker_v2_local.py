import json

from scripts.train_reranker_v2_local import load_examples


def test_load_examples_creates_positive_and_negative_pairs(tmp_path):
    path = tmp_path / "train.jsonl"
    path.write_text(
        json.dumps(
            {
                "query": "q",
                "positive": {"text": "yes"},
                "additional_positives": [{"text": "also yes"}],
                "hard_negatives": [{"text": "no"}],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    examples = load_examples(path)

    assert len(examples) == 3
    assert [example[2] for example in examples] == [1.0, 1.0, 0.0]
