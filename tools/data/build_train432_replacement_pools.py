"""Retrieve 50 candidates per independently approved replacement query."""
import json

from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.build_train432_independent_eval_pools import build_pools
from tools.data.train432_readiness_artifacts import encode, jsonl, snapshot, verify_snapshot
from tools.data.verify_train432_replacement_questions_v2 import FLOW, verify
from tools.data.finalize_train432_replacement_questions import verify_reviewed_handoff

OUT = FLOW / "04-replacement-pools-v1"
CORPUS = ROOT / "reports/train432-pretrain-v3/05-independent-eval-corpus-v2"
QUESTIONS = FLOW / "03-reviewed-replacements-v1"
TOKENIZER = ROOT / "reports/train332-colab-v2/tokenizer/tokenizer.json"


def main() -> None:
    if verify()["gate"] != "PASS_INDEPENDENT_REPLACEMENT_QUESTION_REVIEW" or verify_reviewed_handoff():
        raise ValueError("reviewed_question_prerequisite_failed")
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    pools, summary = build_pools(corpus_path=CORPUS / "chunks.jsonl", questions=load_jsonl(QUESTIONS / "questions.jsonl"), tokenizer_path=TOKENIZER)
    if summary["queries"] != 14 or summary["candidate_pairs"] != 700 or summary["pool_min"] != 50:
        raise ValueError("replacement_pool_shape_failed")
    snapshot(OUT, {"pools.jsonl": jsonl(pools), "summary.json": encode(summary)}, [QUESTIONS / "questions.jsonl", QUESTIONS / "manifest.json", CORPUS / "chunks.jsonl", CORPUS / "manifest.json", TOKENIZER, ROOT / "traffic_rag/runtime/retriever.py", ROOT / "traffic_corpus/chunking/splitter.py"])
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
