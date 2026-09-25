"""Lazy multilingual-E5 candidate retrieval for the production hybrid path."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Protocol

import numpy as np


class E5RetrieverLike(Protocol):
    def search(self, query: str, *, top_k: int) -> list[dict[str, Any]]: ...


class RuntimeE5Retriever:
    def __init__(
        self,
        *,
        chunks: list[dict[str, Any]],
        embeddings_path: Path,
        metadata_path: Path,
        model_name: str,
        model_cache_dir: Path | None = None,
        local_files_only: bool = False,
        model: Any | None = None,
    ) -> None:
        metadata = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
        chunk_ids = [str(chunk["chunk_id"]) for chunk in chunks]
        if metadata.get("chunk_ids") != chunk_ids:
            raise ValueError("E5 cache chunk order does not match the runtime corpus")
        with np.load(embeddings_path) as payload:
            self.matrix = np.asarray(payload["embeddings"], dtype=np.float32)
        if self.matrix.shape[0] != len(chunks):
            raise ValueError("E5 embedding count does not match the runtime corpus")
        if model is None:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(
                model_name,
                cache_folder=str(model_cache_dir) if model_cache_dir else None,
                local_files_only=local_files_only,
                device="cpu",
            )
            model.max_seq_length = int(metadata.get("max_seq_length") or 512)
        self.model = model
        self.chunks = chunks
        self.query_prefix = str(metadata.get("query_prefix") or "query: ")
        self._search_lock = threading.Lock()

    def search(self, query: str, *, top_k: int) -> list[dict[str, Any]]:
        # SentenceTransformer/torch CPU inference is shared by all retriever
        # variants.  Serialize the tiny query encode so concurrent API workers
        # cannot race inside the same model session.
        with self._search_lock:
            encoded = self.model.encode(
                [f"{self.query_prefix}{query}"],
                batch_size=1,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
        vector = np.asarray(encoded, dtype=np.float32).reshape(-1)
        scores = self.matrix @ vector
        order = np.argsort(-scores)[:top_k]
        return [
            {
                "chunk_id": str(self.chunks[index]["chunk_id"]),
                "doc_id": str(self.chunks[index].get("doc_id") or ""),
                "score": float(scores[index]),
                "retriever": "e5_base",
            }
            for index in order
        ]
