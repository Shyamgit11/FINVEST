"""AI analyst, documents and research reports."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import PlainTextResponse

from app.ai.ingestion import DocumentError
from app.api.deps import DB, CurrentUser
from app.core.config import get_settings
from app.core.rate_limit import RateLimit
from app.models import Conversation, ResearchReport
from app.schemas.api import AskRequest, DocumentKind, DocumentOut, ORMModel, PassageOut, ReportRequest, Ticker
from app.services.analyst import ConversationService, ReportService, report_markdown
from app.services.documents import DocumentService

router = APIRouter()
ai_limit = Depends(RateLimit("ai", 20))
upload_limit = Depends(RateLimit("upload", 10))


class ConversationOut(ORMModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class MessageOut(ORMModel):
    id: int
    role: str
    content: str
    analysis: dict | None
    created_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


class AskResponse(ORMModel):
    conversation: ConversationOut
    question: MessageOut
    answer: MessageOut


class ReportOut(ORMModel):
    id: str
    ticker: str
    title: str
    data_mode: str
    created_at: datetime


class ReportDetail(ReportOut):
    content: dict


# -- analyst -----------------------------------------------------------------------------------------


@router.post("/ai/ask", tags=["AI analyst"], dependencies=[ai_limit])
def ask(body: AskRequest, db: DB, user: CurrentUser) -> AskResponse:
    conversation, question, answer = ConversationService(db, user.id).ask(body)
    return AskResponse(
        conversation=ConversationOut.model_validate(conversation),
        question=MessageOut.model_validate(question),
        answer=MessageOut.model_validate(answer),
    )


@router.get("/ai/conversations", tags=["AI analyst"], response_model=list[ConversationOut])
def conversations(db: DB, user: CurrentUser) -> list[Conversation]:
    return ConversationService(db, user.id).list_all()


@router.get("/ai/conversations/{conversation_id}", tags=["AI analyst"], response_model=ConversationDetail)
def conversation(conversation_id: str, db: DB, user: CurrentUser) -> Conversation:
    return ConversationService(db, user.id).get(conversation_id)


@router.delete(
    "/ai/conversations/{conversation_id}", tags=["AI analyst"], status_code=status.HTTP_204_NO_CONTENT
)
def delete_conversation(conversation_id: str, db: DB, user: CurrentUser) -> None:
    ConversationService(db, user.id).delete(conversation_id)


# -- documents ---------------------------------------------------------------------------------------


@router.get("/documents", tags=["Documents"])
def documents(db: DB, user: CurrentUser) -> list[DocumentOut]:
    return DocumentService(db, user.id).list_all()


@router.post(
    "/documents", tags=["Documents"], status_code=status.HTTP_201_CREATED, dependencies=[upload_limit]
)
def upload_document(
    db: DB,
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
    kind: Annotated[DocumentKind, Form()],
    title: Annotated[str, Form(max_length=200)] = "",
    ticker: Annotated[Ticker | None, Form()] = None,
) -> DocumentOut:
    limit = get_settings().max_upload_mb * 1024 * 1024
    content = file.file.read(limit + 1)  # never reads more than the limit into memory
    if len(content) > limit:
        raise DocumentError(
            f"The file is larger than {get_settings().max_upload_mb} MB.", code="file_too_large"
        )
    filename = file.filename or "document"
    name = title.strip() or filename.rsplit(".", 1)[0].replace("_", " ").strip()[:200] or "Untitled document"
    return DocumentService(db, user.id).ingest_file(content, filename, name, kind, ticker)


@router.get("/documents/search", tags=["Documents"])
def search_documents(
    db: DB,
    user: CurrentUser,
    q: Annotated[str, Query(min_length=2, max_length=300)],
    document_id: str | None = None,
) -> list[PassageOut]:
    passages = DocumentService(db, user.id).search(q, [document_id] if document_id else None, limit=8)
    return [PassageOut(**{**p.__dict__, "page": p.page or 1}) for p in passages]


@router.delete("/documents/{document_id}", tags=["Documents"], status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: str, db: DB, user: CurrentUser) -> None:
    DocumentService(db, user.id).delete(document_id)


# -- reports -----------------------------------------------------------------------------------------


@router.get("/reports", tags=["Research reports"], response_model=list[ReportOut])
def reports(db: DB, user: CurrentUser) -> list[ResearchReport]:
    return ReportService(db, user.id).list_all()


@router.post(
    "/reports",
    tags=["Research reports"],
    status_code=status.HTTP_201_CREATED,
    response_model=ReportDetail,
    dependencies=[ai_limit],
)
def create_report(body: ReportRequest, db: DB, user: CurrentUser) -> ResearchReport:
    return ReportService(db, user.id).create(body.ticker)


@router.get("/reports/{report_id}", tags=["Research reports"], response_model=ReportDetail)
def report(report_id: str, db: DB, user: CurrentUser) -> ResearchReport:
    return ReportService(db, user.id).get(report_id)


@router.get("/reports/{report_id}/markdown", tags=["Research reports"], response_class=PlainTextResponse)
def report_as_markdown(report_id: str, db: DB, user: CurrentUser) -> str:
    return report_markdown(ReportService(db, user.id).get(report_id))


@router.delete("/reports/{report_id}", tags=["Research reports"], status_code=status.HTTP_204_NO_CONTENT)
def delete_report(report_id: str, db: DB, user: CurrentUser) -> None:
    ReportService(db, user.id).delete(report_id)
