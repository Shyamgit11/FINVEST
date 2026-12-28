"""Document use cases: ingest, list, search and delete."""

import hashlib
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.embeddings import get_embedder
from app.ai.ingestion import DocumentError, chunk_pages, clean_pages, extract_pages
from app.ai.retrieval import Passage, search
from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.models import Document, DocumentChunk
from app.schemas.api import DocumentOut

logger = logging.getLogger("finvest.documents")
MAX_DOCUMENTS = 50


class DocumentService:
    def __init__(self, db: Session, user_id: str) -> None:
        self.db, self.user_id = db, user_id

    def list_all(self) -> list[DocumentOut]:
        counts = (
            select(DocumentChunk.document_id, func.count().label("n"))
            .group_by(DocumentChunk.document_id)
            .subquery()
        )
        rows = self.db.execute(
            select(Document, counts.c.n)
            .outerjoin(counts, counts.c.document_id == Document.id)
            .where(Document.user_id == self.user_id)
            .order_by(Document.created_at.desc())
        ).all()
        return [DocumentOut.model_validate(d).model_copy(update={"chunk_count": n or 0}) for d, n in rows]

    def get(self, document_id: str) -> Document:
        document = self.db.scalar(
            select(Document).where(Document.id == document_id, Document.user_id == self.user_id)
        )
        if not document:
            raise NotFoundError("Document not found.")
        return document

    def ingest_file(
        self, content: bytes, filename: str, title: str, kind: str, ticker: str | None
    ) -> DocumentOut:
        digest = hashlib.sha256(content).hexdigest()
        duplicate = select(Document.id).where(
            Document.user_id == self.user_id, Document.content_sha256 == digest
        )
        if self.db.scalar(duplicate):
            raise ConflictError("You have already uploaded this file.")
        pages = extract_pages(content, filename, get_settings().max_document_pages)
        return self.ingest_pages(pages, title, kind, ticker, digest)

    def ingest_pages(
        self,
        pages: list[str],
        title: str,
        kind: str,
        ticker: str | None,
        digest: str,
        *,
        is_sample: bool = False,
    ) -> DocumentOut:
        total = self.db.scalar(select(func.count()).where(Document.user_id == self.user_id))
        if total >= MAX_DOCUMENTS:
            raise ConflictError(f"You can keep up to {MAX_DOCUMENTS} documents. Delete one first.")
        chunks = chunk_pages(clean_pages(pages))
        if sum(len(c.text) for c in chunks) < 40:
            raise DocumentError(
                "No readable text was found. Scanned documents need text recognition (OCR) before upload."
            )
        embedder = get_embedder()
        vectors = embedder.embed([c.text for c in chunks])
        document = Document(
            user_id=self.user_id,
            title=title,
            kind=kind,
            ticker=ticker,
            page_count=len(pages),
            content_sha256=digest,
            embedding_model=embedder.name,
            is_sample=is_sample,
        )
        document.chunks = [
            DocumentChunk(page=c.page, position=c.position, text=c.text, embedding=v)
            for c, v in zip(chunks, vectors, strict=True)
        ]
        self.db.add(document)
        self.db.commit()
        logger.info("Ingested document %s: %d pages, %d chunks", document.id, len(pages), len(chunks))
        return DocumentOut.model_validate(document).model_copy(update={"chunk_count": len(chunks)})

    def delete(self, document_id: str) -> None:
        self.db.delete(self.get(document_id))
        self.db.commit()

    def search(
        self, query: str, document_ids: list[str] | None = None, ticker: str | None = None, limit: int = 6
    ) -> list[Passage]:
        return search(
            self.db,
            self.user_id,
            get_embedder(),
            query,
            document_ids=document_ids,
            ticker=ticker,
            limit=limit,
        )
