"""Train the v2 cross-encoder with the hybrid hard-negative bundle.

This is a CPU/GPU fallback for environments where the newer
``CrossEncoderTrainer`` API is unavailable. Colab's generated notebook remains
the preferred training path.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

def load_examples(path: Path) -> list[tuple[str, str, float]]:
    rows: list[tuple[str, str, float]] = []
    for line in (path).read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        rows.extend(
            (case["query"], positive["text"], 1.0)
            for positive in [case["positive"], *case.get("additional_positives", [])]
        )
        rows.extend(
            (case["query"], negative["text"], 0.0)
            for negative in case["hard_negatives"]
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, default=Path("data/laws/workspace_v2/colab/traffic-rag-reranker-v2/bundle"))
    parser.add_argument("--output", type=Path, default=Path("models/legal-reranker-v2"))
    parser.add_argument("--base-model", default="cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--max-length", type=int, default=384)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    args = parser.parse_args()

    import torch
    from sentence_transformers import InputExample
    from sentence_transformers.cross_encoder import CrossEncoder
    from torch.utils.data import DataLoader

    train = [InputExample(texts=[query, text], label=label) for query, text, label in load_examples(args.bundle / "train.jsonl")]
    validation = [InputExample(texts=[query, text], label=label) for query, text, label in load_examples(args.bundle / "validation.jsonl")]
    train_loader = DataLoader(train, shuffle=True, batch_size=args.batch_size)
    model = CrossEncoder(
        args.base_model,
        num_labels=1,
        max_length=args.max_length,
        device="cuda" if torch.cuda.is_available() else "cpu",
    )
    print({"device": str(model.model.device), "train_pairs": len(train), "validation_pairs": len(validation)})
    model.fit(
        train_dataloader=train_loader,
        epochs=args.epochs,
        warmup_steps=max(1, len(train_loader) // 10),
        optimizer_params={"lr": args.learning_rate},
        use_amp=torch.cuda.is_available(),
        output_path=str(args.output),
        save_best_model=False,
        show_progress_bar=True,
    )
    print(f"Saved reranker: {args.output}")


if __name__ == "__main__":
    main()
