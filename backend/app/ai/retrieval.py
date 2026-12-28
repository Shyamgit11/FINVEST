"""Vector search over a user's own document chunks, with a light keyword re-rank."""

from dataclasses import dataclass

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.embeddings import Embedder, _tokens
from app.models import Document, DocumentChunk

CANDIDATES = 24


@dataclass(frozen=True)
class Passage:
    document_id: str
    document_title: str
    ticker: str | None
    page: int | None  # None when the source has no pages
    text: str
    score: float


def search(
    db: Session,
    user_id: str,
    embedder: Embedder,
    query: str,
    *,
    document_ids: list[str] | None = None,
    ticker: str | None = None,
    limit: int = 6,
) -> list[Passage]:
    vector = embedder.embed([query])[0]
    if not any(vector):
        return []
    # Ownership is part of the query itself, so other users' passages are never candidates.
    statement = (
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(Document.user_id == user_id, Document.embedding_model == embedder.name)
    )
    if document_ids:
        statement = statement.where(Document.id.in_(document_ids))
    if ticker:
        statement = statement.where(Document.ticker == ticker)

    if db.get_bind().dialect.name == "postgresql":
        distance = DocumentChunk.embedding.cosine_distance(vector)
        found = db.execute(statement.add_columns(distance).order_by(distance).limit(CANDIDATES)).all()
        rows = [(chunk, document, 1 - float(d)) for chunk, document, d in found]
    else:
        found = db.execute(statement).all()
        if not found:
            return []
        matrix = np.asarray([chunk.embedding for chunk, _ in found], dtype=float)
        norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(vector)
        scores = matrix @ np.asarray(vector) / np.where(norms == 0, 1, norms)
        rows = [(*found[i], float(scores[i])) for i in np.argsort(-scores)[:CANDIDATES]]

    terms = {t for t in _tokens(query) if "_" not in t}

    ranked = []
    for chunk, document, similarity in rows:
        coverage = len(terms & set(_tokens(chunk.text))) / len(terms) if terms else 0.0
        if similarity < embedder.min_score or (embedder.needs_shared_term and not coverage):
            continue
        ranked.append((0.7 * similarity + 0.3 * coverage, chunk, document))
    ranked.sort(key=lambda r: -r[0])
    return [
        Passage(
            document_id=document.id,
            document_title=document.title,
            ticker=document.ticker,
            page=chunk.page if document.page_count > 1 else None,
            text=chunk.text,
            score=round(score, 4),
        )
        for score, chunk, document in ranked[:limit]
    ]
