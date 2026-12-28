"""AI analyst use case: gather evidence, ask the engine, verify, store."""

import logging
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.engines import get_engine
from app.ai.evidence import EvidenceBook, add_company, add_definitions
from app.ai.verifier import verify
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import Conversation, Message, ResearchReport
from app.models.entities import utcnow
from app.providers import get_provider
from app.schemas.analysis import Analysis
from app.schemas.api import AskRequest
from app.services import market
from app.services.documents import DocumentService

logger = logging.getLogger("finvest.analyst")
HISTORY_MESSAGES = 6
# First words that are also ordinary English or finance words cannot identify a company alone.
AMBIGUOUS = {"the", "first", "general", "american", "national", "united", "global", "international", "bank"}


def detect_tickers(question: str) -> list[str]:
    """Companies named in the question, in order of appearance (at most two)."""
    provider = get_provider()
    found: list[tuple[int, str]] = []
    text = question.lower()
    for ticker in provider.universe():
        names = [ticker.lower()]
        if ticker.endswith(".SIM"):
            names.append(ticker.removesuffix(".SIM").lower())
        try:
            name = provider.profile(ticker).name.lower()
            first = name.split()[0]
            names.append(name)
            if len(first) > 3 and first not in AMBIGUOUS:
                names.append(first)
        except AppError:
            pass
        positions = [
            m.start() for n in names if (m := re.search(rf"(?<![\w.]){re.escape(n)}(?!\w)", text)) is not None
        ]
        # Very short real tickers (A, IT, ALL) read as words unless written in capitals.
        if positions and len(ticker) <= 3 and not re.search(rf"\b{re.escape(ticker)}\b", question):
            positions = [p for n in names[1:] if (p := text.find(n)) >= 0]
        if positions:
            found.append((min(positions), ticker))
    return [t for _, t in sorted(found)[:2]]


def search_terms(question: str) -> str:
    """Drop words about the document itself: 'annual report' would match every cover page."""
    text = re.sub(
        r"\b(?:annual|quarterly)?\s*(?:reports?|documents?|transcripts?|filings?|files?)\b|\bsays?\b|\bsummar\w+",
        " ",
        question,
        flags=re.IGNORECASE,
    )
    return text if len(re.findall(r"[A-Za-z]{4,}", text)) >= 1 else question


def analyse(
    db: Session,
    user_id: str,
    question: str,
    tickers: list[str],
    document_ids: list[str],
    history: list[dict[str, str]] | None = None,
) -> Analysis:
    book = EvidenceBook()
    for ticker in tickers[:2]:
        comparison = market.peers(ticker)
        add_company(book, ticker, comparison.medians, comparison.scope)
    add_definitions(book, question)

    documents = DocumentService(db, user_id)
    query = search_terms(question)
    if document_ids:
        for document_id in document_ids:
            documents.get(document_id)  # a clear 404 instead of a silently empty search
        passages = documents.search(query, document_ids=document_ids)
    elif tickers:
        passages = [p for t in tickers[:2] for p in documents.search(query, ticker=t, limit=3)]
    else:
        passages = documents.search(query)
    for p in passages:
        book.add(
            "document",
            label=p.document_title,
            display=p.text,
            source=f"{p.document_title}{f', page {p.page}' if p.page else ''}",
            ticker=p.ticker,
            document_id=p.document_id,
            page=p.page,
        )

    engine = get_engine()
    draft = engine.answer(question, book, history or [])
    sections, summary_ok, verification = verify(draft, book)
    if verification.unverified:
        logger.warning("%d of %d claims failed verification", verification.unverified, verification.claims)
    cited = {i for s in sections for c in s.claims for i in c.evidence}
    return Analysis(
        summary=draft.summary,
        summary_verified=summary_ok,
        sections=sections,
        limitations=draft.limitations,
        follow_ups=draft.follow_ups[:4],
        evidence=[e for e in book.items if e.id in cited],
        verification=verification,
        engine=engine.name,
        engine_mode=engine.mode,
        data_mode=get_provider().meta().mode,
        tickers=list(book.names),
    )


class ConversationService:
    def __init__(self, db: Session, user_id: str) -> None:
        self.db, self.user_id = db, user_id

    def list_all(self) -> list[Conversation]:
        query = (
            select(Conversation)
            .where(Conversation.user_id == self.user_id)
            .order_by(Conversation.updated_at.desc())
            .limit(50)
        )
        return list(self.db.scalars(query))

    def get(self, conversation_id: str) -> Conversation:
        conversation = self.db.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == self.user_id
            )
        )
        if not conversation:
            raise NotFoundError("Conversation not found.")
        return conversation

    def delete(self, conversation_id: str) -> None:
        self.db.delete(self.get(conversation_id))
        self.db.commit()

    def ask(self, request: AskRequest) -> tuple[Conversation, Message, Message]:
        conversation = self.get(request.conversation_id) if request.conversation_id else None
        earlier = list(conversation.messages) if conversation else []
        if len(earlier) >= 100:
            raise ConflictError("This conversation is full. Start a new one.")

        named = detect_tickers(request.question)
        # An explicit choice wins, then names in the question, then the previous answer's companies.
        tickers = list(request.tickers) or named
        if request.tickers and named:
            tickers = list(dict.fromkeys([*request.tickers, *named]))
        if not tickers and not request.document_ids:
            last = next((m.analysis for m in reversed(earlier) if m.analysis), None)
            tickers = last["tickers"] if last else []

        analysis = analyse(
            self.db,
            self.user_id,
            request.question,
            tickers,
            request.document_ids,
            [{"role": m.role, "content": m.content} for m in earlier[-HISTORY_MESSAGES:]],
        )
        # Saved only after the engine succeeds, so a failed call leaves no half conversation.
        if conversation is None:
            conversation = Conversation(user_id=self.user_id, title=request.question[:117])
            self.db.add(conversation)
        question = Message(role="user", content=request.question)
        lines = [
            analysis.summary,
            *(c.text for s in analysis.sections for c in s.claims if c.kind != "unverified"),
        ]
        answer = Message(
            role="assistant", content="\n".join(lines), analysis=analysis.model_dump(mode="json")
        )
        conversation.messages.append(question)
        self.db.flush()  # keeps the question's id below the answer's
        conversation.messages.append(answer)
        conversation.updated_at = utcnow()
        self.db.commit()
        return conversation, question, answer


REPORT_QUESTION = (
    "Write a company research note: results, profitability, balance sheet strength, valuation against peers, "
    "strengths and weaknesses visible in the figures."
)


class ReportService:
    def __init__(self, db: Session, user_id: str) -> None:
        self.db, self.user_id = db, user_id

    def list_all(self) -> list[ResearchReport]:
        query = (
            select(ResearchReport)
            .where(ResearchReport.user_id == self.user_id)
            .order_by(ResearchReport.created_at.desc())
        )
        return list(self.db.scalars(query))

    def get(self, report_id: str) -> ResearchReport:
        report = self.db.scalar(
            select(ResearchReport).where(
                ResearchReport.id == report_id, ResearchReport.user_id == self.user_id
            )
        )
        if not report:
            raise NotFoundError("Report not found.")
        return report

    def delete(self, report_id: str) -> None:
        self.db.delete(self.get(report_id))
        self.db.commit()

    def create(self, ticker: str) -> ResearchReport:
        if len(self.list_all()) >= 100:
            raise ConflictError("You can keep up to 100 reports. Delete one first.")
        company = market.company(ticker)
        analysis = analyse(self.db, self.user_id, REPORT_QUESTION, [ticker], [])
        report = ResearchReport(
            user_id=self.user_id,
            ticker=company.profile.ticker,
            title=f"{company.profile.name}: research note",
            data_mode=company.meta.mode,
            content={
                "company": company.model_dump(mode="json"),
                "peers": market.peers(ticker).model_dump(mode="json"),
                "analysis": analysis.model_dump(mode="json"),
            },
        )
        self.db.add(report)
        self.db.commit()
        return report


def report_markdown(report: ResearchReport) -> str:
    from app.ai.evidence import format_value

    company, analysis = report.content["company"], report.content["analysis"]
    lines = [
        f"# {report.title}",
        "",
        f"{company['profile']['ticker']} | {company['profile']['sector']} | created {report.created_at:%d %b %Y}",
        "",
        f"**{company['meta']['label']}.** {company['meta']['note']}",
        "",
        f"Written by: {analysis['engine']}. {analysis['disclaimer']}",
        "",
        analysis["summary"],
        "",
        "## Key figures",
        "",
        "| Metric | Value | Period |",
        "|---|---:|---|",
    ]
    currency = company["profile"]["currency"]
    for m in company["metrics"].values():
        value = format_value(m["value"], m["unit"], currency) if m["value"] is not None else m["reason"]
        lines.append(f"| {m['label']} | {value} | {m['period']} |")
    for section in analysis["sections"]:
        lines += ["", f"## {section['heading']}", ""]
        for claim in section["claims"]:
            flag = f" (unverified: {claim['issue']})" if claim["kind"] == "unverified" else ""
            lines.append(f"- [{claim['kind']}] {claim['text']} [{', '.join(claim['evidence'])}]{flag}")
    lines += ["", "## Limitations", "", *(f"- {x}" for x in analysis["limitations"]), "", "## Sources", ""]
    for e in analysis["evidence"]:
        shown = "passage" if e["kind"] == "document" else e["display"]
        lines.append(f"- {e['id']}: {e['label']}, {shown}. {e['period'] or ''} Source: {e['source']}")
    return "\n".join(lines) + "\n"
