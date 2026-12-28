"""Text embedding providers for document search."""

import re
from collections.abc import Sequence
from functools import lru_cache
from typing import Protocol

import httpx
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, HashingVectorizer

from app.core.config import get_settings
from app.core.errors import UpstreamError
from app.models.entities import EMBEDDING_DIM


class Embedder(Protocol):
    name: str
    min_score: float
    """Similarity below which a passage counts as unrelated."""
    needs_shared_term: bool
    """Whether a match without any common word can only be a hashing accident."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


def _stem(word: str) -> str:
    """Strip common endings so that 'borrowings' and 'borrowing' share a feature."""
    for suffix in ("ations", "ation", "ings", "ing", "ies", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word.removesuffix(suffix)
    return word


def _tokens(text: str) -> list[str]:
    words = [
        _stem(w) for w in re.findall(r"[a-z][a-z&-]+|\d{4}", text.lower()) if w not in ENGLISH_STOP_WORDS
    ]
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:], strict=False)]


class LocalEmbedder:
    """Hashed word and word-pair vectors. Free and offline, but matches wording, not meaning."""

    name = f"local-hashing-{EMBEDDING_DIM}"
    min_score = 0.06
    needs_shared_term = True

    def __init__(self) -> None:
        self._vectorizer = HashingVectorizer(n_features=EMBEDDING_DIM, analyzer=_tokens, norm="l2")

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return self._vectorizer.transform(texts).toarray().tolist()


class OpenAIEmbedder:
    min_score = 0.2
    needs_shared_term = False

    def __init__(self, api_key: str, model: str, client: httpx.Client | None = None) -> None:
        self.name = f"{model}-{EMBEDDING_DIM}"
        self._model = model
        self._client = client or httpx.Client(timeout=60)
        self._headers = {"Authorization": f"Bearer {api_key}"}

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), 64):
            try:
                response = self._client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers=self._headers,
                    json={
                        "model": self._model,
                        "input": list(texts[start : start + 64]),
                        "dimensions": EMBEDDING_DIM,
                    },
                )
                response.raise_for_status()
                rows = sorted(response.json()["data"], key=lambda r: r["index"])
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                raise UpstreamError(
                    "The embedding provider could not be reached.", code="embedding_error"
                ) from exc
            vectors.extend(r["embedding"] for r in rows)
        return vectors


@lru_cache
def get_embedder() -> Embedder:
    settings = get_settings()
    if settings.embedding_provider == "openai":
        return OpenAIEmbedder(settings.openai_api_key, settings.openai_embedding_model)
    return LocalEmbedder()
