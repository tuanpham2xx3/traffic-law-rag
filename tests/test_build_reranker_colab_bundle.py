import json
from pathlib import Path

from scripts.build_reranker_colab_bundle import (
    build_examples,
    build_environment_check_notebook,
    build_notebook,
    load_external_rankings,
    merge_rankings,
    split_grouped_cases,
    validate_no_leakage,
)


def test_grouped_split_keeps_shared_positive_chunks_together():
    cases = [
        {"id": "a", "relevant_chunk_ids": ["same"]},
        {"id": "b", "relevant_chunk_ids": ["same"]},
        {"id": "c", "relevant_chunk_ids": ["other"]},
        {"id": "d", "relevant_chunk_ids": ["third"]},
    ]
    splits = split_grouped_cases(cases, seed=20260924)
    owner = {
        case["id"]: split
        for split, rows in splits.items()
        for case in rows
    }
    assert owner["a"] == owner["b"]
    validate_no_leakage(splits)


def test_build_examples_excludes_gold_chunks_from_hard_negatives():
    chunks = {
        "p": {"chunk_id": "p", "doc_id": "law", "text": "positive"},
        "n1": {"chunk_id": "n1", "doc_id": "law", "text": "negative one"},
        "n2": {"chunk_id": "n2", "doc_id": "law", "text": "negative two"},
    }
    cases = [
        {
            "id": "case-1",
            "query": "question",
            "relevant_chunk_ids": ["p"],
            "expected_doc_ids": ["law"],
        }
    ]
    rankings = {"case-1": ["p", "n1", "n2"]}
    rows = build_examples(cases, rankings, chunks, max_negatives=2)
    assert len(rows) == 1
    assert rows[0]["positive"]["chunk_id"] == "p"
    assert [row["chunk_id"] for row in rows[0]["hard_negatives"]] == ["n1", "n2"]


def test_load_external_rankings_reads_selected_variant(tmp_path):
    path = tmp_path / "benchmark.json"
    path.write_text(
        json.dumps(
            {
                "details": {
                    "hybrid": [
                        {"id": "case-1", "candidate_chunk_ids": ["a", "b"]},
                    ]
                }
            }
        ),
        encoding="utf-8",
    )

    assert load_external_rankings(path, "hybrid") == {"case-1": ["a", "b"]}


def test_bundle_rows_are_json_serializable():
    chunks = {
        "p": {"chunk_id": "p", "doc_id": "law", "text": "đúng"},
        "n": {"chunk_id": "n", "doc_id": "law", "text": "sai"},
    }
    rows = build_examples(
        [{"id": "x", "query": "hỏi", "relevant_chunk_ids": ["p"]}],
        {"x": ["n"]},
        chunks,
        max_negatives=1,
    )
    assert json.loads(json.dumps(rows, ensure_ascii=False))[0]["query"] == "hỏi"


def test_notebook_is_one_click_and_persists_outputs_to_drive():
    notebook = build_notebook("TRAIN_COLAB/traffic-rag-reranker-v1")
    source = "\n".join(
        line
        for cell in notebook["cells"]
        for line in cell.get("source", [])
    )
    assert "drive.mount" in source
    assert "MyDrive/TRAIN_COLAB/traffic-rag-reranker-v1" in source
    assert "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1" in source
    assert "CrossEncoderTrainer" in source
    assert "benchmark_results.json" in source
    assert "onnx" in source.lower()
    assert '"optimum-cli", "export", "onnx"' in source
    assert '"--library-name", "transformers"' in source
    assert '"protobuf>=5.29.1,<6"' in source
    assert '"sympy==1.13.3"' in source
    assert "import sympy.printing" in source
    assert "%pip -q uninstall -y diffusers" in source


def test_environment_check_notebook_covers_the_training_stack():
    notebook = build_environment_check_notebook("TRAIN_COLAB/traffic-rag-reranker-v1")
    source = "\n".join(
        line
        for cell in notebook["cells"]
        for line in cell.get("source", [])
    )
    for expected in (
        "sentence_transformers",
        "transformers",
        "datasets",
        "accelerate",
        "onnxruntime",
        "sklearn",
        "google.protobuf",
        "sympy.printing",
        "CrossEncoderTrainer",
        "optimum-cli",
        "torch.cuda.is_available",
        "environment_report.json",
        "manifest.json",
    ):
        assert expected in source
    assert "COLAB ENVIRONMENT: PASS" in source
    assert "COLAB ENVIRONMENT: FAIL" in source


def test_generated_notebook_python_cells_compile():
    for notebook in (
        build_notebook("TRAIN_COLAB/traffic-rag-reranker-v1"),
        build_environment_check_notebook("TRAIN_COLAB/traffic-rag-reranker-v1"),
    ):
        for index, cell in enumerate(notebook["cells"]):
            if cell.get("cell_type") != "code":
                continue
            source = "".join(cell.get("source", []))
            if source.lstrip().startswith(("%", "!")):
                continue
            compile(source, f"cell-{index}", "exec")


def test_merge_rankings_keeps_order_and_deduplicates_fallbacks():
    assert merge_rankings(["positive"], ["positive", "n1"], ["n1", "n2"]) == [
        "positive",
        "n1",
        "n2",
    ]
