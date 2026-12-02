"""CPU cross-encoder with pinned weights and stable tie-breaking."""
import numpy as np
from dataclasses import replace
from functools import cached_property

from .config import RERANK_MODEL, RERANK_REVISION, RERANK_CANDIDATES


class CrossEncoderReranker:
    def __init__(self, model=None):
        self._model = model

    @cached_property
    def model(self):
        if self._model is not None:
            return self._model
        import torch
        from sentence_transformers import CrossEncoder
        torch.set_num_threads(4)
        return CrossEncoder(RERANK_MODEL, revision=RERANK_REVISION,
                            device="cpu", max_length=512, trust_remote_code=False,
                            local_files_only=True)

    def __call__(self, question, hits):
        head = hits[:RERANK_CANDIDATES]
        if not head:
            return hits
        scores = np.asarray(self.model.predict(
            [(question, hit.text) for hit in head],
            batch_size=8, show_progress_bar=False)).reshape(-1)
        if len(scores) != len(head) or not np.isfinite(scores).all():
            raise ValueError("Invalid cross-encoder scores")
        order = np.argsort(-scores, kind="stable")
        # Preserve raw retrieval scores; expose cross-encoder scores for gating.
        return [replace(head[i], cross_score=float(scores[i])) for i in order] + hits[len(head):]


def download_models():
    from .embeddings import E5
    from huggingface_hub import snapshot_download
    E5().model()
    snapshot_download(RERANK_MODEL, revision=RERANK_REVISION,
                      allow_patterns=["config.json", "model.safetensors", "tokenizer.json",
                                      "tokenizer_config.json", "special_tokens_map.json",
                                      "sentencepiece.bpe.model"])
    CrossEncoderReranker().model


if __name__ == "__main__":
    download_models()
