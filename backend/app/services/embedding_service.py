import hashlib
from typing import Iterable, List

import numpy as np

from app.config import settings


class EmbeddingService:
    batch_size = 100

    @property
    def dimensions(self) -> int:
        return settings.embedding_dimensions

    @property
    def model_name(self) -> str:
        return (
            settings.gemini_embedding_model
            if settings.gemini_api_key and settings.embedding_provider == "gemini"
            else self.local_model_name
        )

    @property
    def local_model_name(self) -> str:
        return f"local-hash-{self.dimensions}-v1"

    def embed(self, text: str, task_type: str = "RETRIEVAL_QUERY") -> np.ndarray:
        return self.embed_many([text], task_type=task_type)[0]

    def embed_many(
        self,
        texts: Iterable[str],
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> np.ndarray:
        texts = list(texts)
        if not texts:
            return np.empty((0, self.dimensions), dtype=np.float32)
        if not settings.gemini_api_key or settings.embedding_provider == "local":
            return np.vstack([self._local_embed(text) for text in texts])

        import google.generativeai as genai

        genai.configure(api_key=settings.gemini_api_key)
        vectors = []
        try:
            for start in range(0, len(texts), self.batch_size):
                batch = texts[start:start + self.batch_size]
                result = genai.embed_content(
                    model=f"models/{self.model_name}",
                    content=batch,
                    task_type=task_type,
                    output_dimensionality=self.dimensions,
                )
                vectors.extend(result["embedding"])
        except Exception as exc:
            message = str(exc).replace(settings.gemini_api_key, "[redacted]")
            raise RuntimeError(
                f"Gemini embedding request failed ({type(exc).__name__}): {message[:500]}"
            ) from exc

        matrix = np.asarray(vectors, dtype=np.float32)
        if matrix.shape != (len(texts), self.dimensions):
            raise RuntimeError(
                f"Gemini returned embeddings with unexpected shape {matrix.shape}"
            )
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        return np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms != 0)

    def embed_local(self, text: str) -> np.ndarray:
        return self._local_embed(text)

    def embed_many_local(self, texts: Iterable[str]) -> np.ndarray:
        texts = list(texts)
        if not texts:
            return np.empty((0, self.dimensions), dtype=np.float32)
        return np.vstack([self._local_embed(text) for text in texts])

    @classmethod
    def _local_embed(cls, text: str) -> np.ndarray:
        dimensions = settings.embedding_dimensions
        vector = np.zeros(dimensions, dtype=np.float32)
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            for index in range(16):
                vector[digest[index] % dimensions] += 1.0
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector
