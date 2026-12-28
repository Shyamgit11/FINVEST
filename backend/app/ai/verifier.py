"""Grounding check applied to every AI answer before a user sees it.

For each claim: cited ids must exist, facts and calculations must cite suitable evidence, and every
number in the text must match a cited figure at the precision the text uses. A claim that fails is
kept but marked "unverified" with the reason. The check covers numbers and citations; it cannot
judge whether the reasoning in an interpretation is sound.
"""

import re
from dataclasses import dataclass

from app.ai.evidence import EvidenceBook
from app.schemas.analysis import Claim, DraftAnswer, DraftClaim, Evidence, Section, Verification

_SCALES = {
    "tn": 1e12, "trillion": 1e12, "bn": 1e9, "billion": 1e9, "b": 1e9, "m": 1e6, "mn": 1e6, "million": 1e6,
    "k": 1e3, "thousand": 1e3,
}  # fmt: skip
_NUMBER = re.compile(
    r"(?P<currency>[$€£₹])?\s?(?<![\w.])(?P<number>\d[\d,]*(?:\.\d+)?)"
    r"(?:\s?(?P<unit>%|percentage points?|percent|points?|trillion|billion|million|thousand|times|tn|bn|mn|[bmkx])"
    r"(?![A-Za-z]))?",
    re.IGNORECASE,
)
_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_NOT_FIGURES = re.compile(
    rf"\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{1,2}}\s+{_MONTHS}\.?(?:\s+\d{{4}})?\b|\b{_MONTHS}\.?\s+\d{{1,2}},?\s+\d{{4}}\b"
    r"|\b(?:FY|Q|H)\s?\d{1,4}\b|\bpages?\s+\d+(?:\s?(?:-|to|and)\s?\d+)?|\b10-[KQ]\b"
    r"|\b\d+[\s-]+(?:months?|weeks?|days?|quarters?|years?)\b|\b[CDFG]\d+\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Figure:
    text: str
    value: float
    tolerance: float
    family: str  # percent, multiple, currency or plain
    mantissa: float


def extract_figures(text: str) -> list[Figure]:
    figures = []
    for match in _NUMBER.finditer(_NOT_FIGURES.sub(" ", text)):
        raw = match["number"].rstrip(",").replace(",", "")
        unit = (match["unit"] or "").lower()
        number = float(raw)
        if not unit and not match["currency"] and "." not in raw and (number <= 12 or 1900 <= number <= 2100):
            continue  # counts such as "three of 12 companies" and calendar years
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        step = 0.5 * 10**-decimals
        if unit == "%" or unit.startswith(("percent", "point")):
            scale, family = 0.01, "percent"
        elif unit in ("x", "times"):
            scale, family = 1.0, "multiple"
        else:
            scale = _SCALES.get(unit, 1.0)
            family = "currency" if match["currency"] or unit in _SCALES else "plain"
        # A hair of slack covers values that sit exactly on a rounding boundary.
        figures.append(Figure(match[0].strip(), number * scale, step * scale * 1.02, family, number))
    return figures


_UNIT_FAMILY = {"percent": "percent", "points": "percent", "multiple": "multiple", "usd": "currency",
                "usd_per_share": "currency"}  # fmt: skip


def supports(figure: Figure, evidence: Evidence) -> bool:
    if evidence.value is not None:
        family = _UNIT_FAMILY.get(evidence.unit or "", "plain")
        if figure.family not in (family, "plain"):
            return False
        # Signs are carried by words ("fell 3%"), so magnitudes are compared.
        return abs(figure.value - abs(evidence.value)) <= figure.tolerance
    if evidence.kind != "document":
        return False
    for other in extract_figures(evidence.display):
        if other.family == figure.family and abs(other.value - figure.value) <= figure.tolerance:
            return True
        # Tables state their scale once ("in millions"), so the bare digits may be all there is.
        if "plain" in (other.family, figure.family) and other.mantissa == figure.mantissa:
            return True
    return False


def _strip_names(text: str, book: EvidenceBook) -> str:
    for ticker, name in book.names.items():
        text = text.replace(name, " ").replace(ticker, " ")
    return text


def check_claim(draft: DraftClaim, book: EvidenceBook) -> tuple[Claim, int]:
    known = [book.get(i) for i in dict.fromkeys(draft.evidence)]
    cited = [e for e in known if e]
    removed = len(known) - len(cited)
    ids = [e.id for e in cited]

    def reject(issue: str) -> tuple[Claim, int]:
        return Claim(kind="unverified", text=draft.text, evidence=ids, issue=issue), removed

    if not cited:
        return reject("No valid source is cited.")
    kind = draft.kind
    if kind == "fact" and all(e.kind == "calculation" for e in cited):
        kind = "calculation"  # right figure, wrong label
    if kind == "calculation" and all(e.kind == "definition" for e in cited):
        kind = "fact"
    figures = extract_figures(_strip_names(draft.text, book))
    unsupported = [f.text for f in figures if not any(supports(f, e) for e in cited)]
    if unsupported:
        return reject(f"Not found in the cited sources: {', '.join(unsupported)}.")
    return Claim(kind=kind, text=draft.text, evidence=ids), removed


def verify(draft: DraftAnswer, book: EvidenceBook) -> tuple[list[Section], bool, Verification]:
    sections, removed_total, claims = [], 0, []
    for section in draft.sections:
        checked = []
        for item in section.claims:
            claim, removed = check_claim(item, book)
            removed_total += removed
            checked.append(claim)
        claims.extend(checked)
        if checked:
            sections.append(Section(heading=section.heading, claims=checked))
    unverified = sum(c.kind == "unverified" for c in claims)
    summary_ok = all(
        any(supports(f, e) for e in book.items) for f in extract_figures(_strip_names(draft.summary, book))
    )
    return (
        sections,
        summary_ok,
        Verification(
            claims=len(claims),
            verified=len(claims) - unverified,
            unverified=unverified,
            removed_citations=removed_total,
        ),
    )
