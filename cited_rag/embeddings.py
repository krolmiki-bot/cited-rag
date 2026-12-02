"""Local E5 embeddings; normalized vectors make dot product equal cosine."""
from functools import lru_cache
import numpy as np
from .config import EMBED_MODEL


class E5:
    def __init__(self, model_name: str = EMBED_MODEL):
        self.model_name = model_name

    @lru_cache(maxsize=1)
    def model(self):
        from sentence_transformers import SentenceTransformer
        import torch
        torch.set_num_threads(4)
        kwargs = {"device": "cpu", "trust_remote_code": False}
        if self.model_name == "intfloat/multilingual-e5-small":
            kwargs["revision"] = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
        try:
            return SentenceTransformer(self.model_name, local_files_only=True, **kwargs)
        except OSError:
            return SentenceTransformer(self.model_name, **kwargs)

    def encode(self, texts):
        return np.asarray(self.model().encode(texts, normalize_embeddings=True,
                          batch_size=16, show_progress_bar=False), dtype=np.float32)

    def passages(self, texts):
        return self.encode([f"passage: {text}" for text in texts])

    def query(self, text):
        return self.encode([f"query: {text}"])[0]
