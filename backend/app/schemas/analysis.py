"""Structured output of the AI analyst. The same shape comes from Claude and from demo mode."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class Evidence(BaseModel):
    """One citable item handed to the model. Only the backend creates these."""

    id: str  # F1 reported fact, C1 calculated metric, D1 document passage, G1 definition
    kind: Literal["fact", "calculation", "document", "definition"]
    label: str
    value: float | None = None
    unit: str | None = None
    display: str
    period: str | None = None
    source: str
    formula: str | None = None
    ticker: str | None = None
    document_id: str | None = None
    page: int | None = None


class DraftClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["fact", "calculation", "interpretation"]
    text: str
    evidence: list[str]


class DraftSection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    heading: str
    claims: list[DraftClaim]


class DraftAnswer(BaseModel):
    """What the language model must return."""

    model_config = ConfigDict(extra="forbid")
    summary: str
    sections: list[DraftSection]
    limitations: list[str]
    follow_ups: list[str]


class Claim(BaseModel):
    kind: Literal["fact", "calculation", "interpretation", "unverified"]
    text: str
    evidence: list[str]
    issue: str | None = None  # why the verifier did not accept the claim


class Section(BaseModel):
    heading: str
    claims: list[Claim]


class Verification(BaseModel):
    claims: int
    verified: int
    unverified: int
    removed_citations: int


class Analysis(BaseModel):
    summary: str
    summary_verified: bool
    sections: list[Section]
    limitations: list[str]
    follow_ups: list[str]
    evidence: list[Evidence]
    verification: Verification
    engine: str
    engine_mode: Literal["demo", "live"]
    data_mode: Literal["demo", "live"]
    tickers: list[str]
    disclaimer: str = "Research support only. Not investment advice, and not a recommendation to buy or sell."
