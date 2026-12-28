"""Rule-based analyst used when no language model is configured.

It fills sentences from the evidence book, passes through the same verifier as Claude, and is
labelled as rule-based in the UI. It shows the full workflow without pretending to be an LLM.
"""

import re

from app.ai.evidence import EvidenceBook
from app.schemas.analysis import DraftAnswer, DraftClaim, DraftSection, Evidence


def _claim(kind: str, text: str, *evidence: Evidence | None) -> DraftClaim:
    return DraftClaim(kind=kind, text=text, evidence=[e.id for e in evidence if e])


def _direction(e: Evidence, up: str = "rose", down: str = "fell") -> str:
    return f"{up if e.value >= 0 else down} {e.display.lstrip('+-')}"


class _Company:
    def __init__(self, book: EvidenceBook, ticker: str) -> None:
        self.book, self.ticker, self.name = book, ticker, book.names[ticker]

    def __getitem__(self, key: str) -> Evidence | None:
        return self.book.find(self.ticker, key)

    def results(self) -> list[DraftClaim]:
        claims = []
        revenue, growth, income = self["revenue"], self["revenue_growth"], self["net_income"]
        if revenue:
            claims.append(_claim("fact", f"Revenue was {revenue.display} in the {revenue.period}.", revenue))
        if growth:
            claims.append(
                _claim("calculation", f"That revenue {_direction(growth)} from the year before.", growth)
            )
        if income:
            word = "Net income was" if income.value >= 0 else "The company made a net loss of"
            claims.append(_claim("fact", f"{word} {income.display.lstrip('-')} in the same period.", income))
        margin = self["operating_margin"]
        if margin:
            claims.append(
                _claim(
                    "calculation", f"Operating margin was {margin.display}, before interest and tax.", margin
                )
            )
        return claims

    def quarter(self) -> list[DraftClaim]:
        claims = []
        revenue, growth = self["q_revenue"], self["q_revenue_growth"]
        if revenue:
            claims.append(
                _claim("fact", f"{revenue.label.split(', ')[1]} revenue was {revenue.display}.", revenue)
            )
        if growth:
            claims.append(
                _claim(
                    "calculation",
                    f"Revenue {_direction(growth)} from the same quarter a year earlier.",
                    growth,
                )
            )
        income, prior = self["q_net_income"], self["q_prior_net_income"]
        if income and prior:
            claims.append(
                _claim(
                    "fact",
                    f"Net income was {income.display}, compared with {prior.display} a year earlier.",
                    income,
                    prior,
                )
            )
        cash = self["q_free_cash_flow"]
        if cash:
            claims.append(_claim("fact", f"Free cash flow for the quarter was {cash.display}.", cash))
        return claims

    def margins(self) -> list[DraftClaim]:
        claims = []
        changes = {}
        for field, label in (
            ("gross_profit", "Gross margin"),
            ("operating_income", "Operating margin"),
            ("net_income", "Net margin"),
        ):
            now, change = self[f"q_{field}_margin"], self[f"q_{field}_margin_change"]
            if now and change:
                changes[field] = change
                claims.append(
                    _claim(
                        "calculation",
                        f"{label} was {now.display}; it {_direction(change)} over the year.",
                        now,
                        change,
                    )
                )
        gross, operating = changes.get("gross_profit"), changes.get("operating_income")
        if gross and operating:
            if abs(gross.value) >= 0.6 * abs(operating.value) and gross.value * operating.value > 0:
                text = "Most of the change in operating margin came from gross margin, which points to pricing, product mix or direct costs."
            elif operating.value > 0:
                text = "Operating margin improved by more than gross margin explains, which points to overheads growing more slowly than sales."
            else:
                text = "Operating margin weakened by more than gross margin explains, which points to overheads growing faster than sales."
            claims.append(_claim("interpretation", text, gross, operating))
        return claims

    def balance_sheet(self) -> list[DraftClaim]:
        claims = []
        debt, cover, current = self["debt_to_equity"], self["interest_cover"], self["current_ratio"]
        if debt:
            claims.append(_claim("calculation", f"Debt to equity was {debt.display} {debt.period}.", debt))
        if cover:
            claims.append(
                _claim(
                    "calculation",
                    f"Operating profit covered the interest bill {cover.value:.1f} times.",
                    cover,
                )
            )
        if current:
            meaning = (
                "which leaves short-term assets above short-term dues"
                if current.value >= 1
                else "which means short-term dues exceed short-term assets"
            )
            claims.append(
                _claim("interpretation", f"The current ratio was {current.display}, {meaning}.", current)
            )
        return claims

    def judged(self) -> tuple[list[DraftClaim], list[DraftClaim]]:
        """Compare with the peer median, or with plain thresholds, and sort into two lists."""
        good, bad = [], []
        for key, label, high_is_good, gap in (
            ("operating_margin", "Operating margin", True, 0.01),
            ("roe", "Return on equity", True, 0.01),
            ("revenue_growth", "Revenue growth", True, 0.01),
            ("debt_to_equity", "Debt to equity", False, 0.1),
        ):
            own, median = self[key], self[f"median_{key}"]
            if own and median and abs(own.value - median.value) >= gap:
                above = own.value > median.value
                text = (
                    f"{label} of {own.display} is {'above' if above else 'below'} the peer median "
                    f"of {median.display}."
                )
                (good if above == high_is_good else bad).append(_claim("interpretation", text, own, median))
        cover = self["interest_cover"]
        if cover and cover.value < 4:
            bad.append(
                _claim(
                    "interpretation",
                    f"Interest cover of {cover.display} leaves limited room if profit falls or borrowing costs rise.",
                    cover,
                )
            )
        elif cover and cover.value > 10:
            good.append(
                _claim(
                    "interpretation",
                    f"Interest cover of {cover.display} makes the debt easy to service.",
                    cover,
                )
            )
        fcf = self["free_cash_flow"]
        if fcf and fcf.value < 0:
            bad.append(
                _claim(
                    "interpretation",
                    f"Free cash flow was {fcf.display}, so growth currently depends on existing cash or new funding.",
                    fcf,
                )
            )
        elif fcf:
            good.append(
                _claim(
                    "interpretation", f"Free cash flow of {fcf.display} funds the business from within.", fcf
                )
            )
        change = self["q_operating_income_margin_change"]
        if change and change.value < -0.005:
            bad.append(
                _claim("interpretation", f"Operating margin {_direction(change)} over the last year.", change)
            )
        elif change and change.value > 0.005:
            good.append(
                _claim("interpretation", f"Operating margin {_direction(change)} over the last year.", change)
            )
        pe, median = self["pe"], self["median_pe"]
        if pe and median and pe.value > 1.25 * median.value:
            bad.append(
                _claim(
                    "interpretation",
                    f"A price of {pe.display} earnings, against a peer median of {median.display}, leaves less room "
                    "for disappointment.",
                    pe,
                    median,
                )
            )
        return good, bad

    def valuation(self) -> list[DraftClaim]:
        claims = []
        for key, label in (
            ("pe", "Price to earnings"),
            ("ev_ebitda", "EV to EBITDA"),
            ("pb", "Price to book"),
        ):
            own, median = self[key], self[f"median_{key}"]
            if own and median:
                claims.append(
                    _claim(
                        "calculation",
                        f"{label} is {own.display}; the peer median is {median.display}.",
                        own,
                        median,
                    )
                )
        return claims


def _overview(c: _Company, good: list, bad: list) -> str:
    margin = c["operating_margin"]
    opening = (
        f"{c.name} earned an operating margin of {margin.display} over the last year. " if margin else ""
    )
    if len(good) > len(bad):
        verdict = "More of the measures checked here are favourable than unfavourable."
    elif len(bad) > len(good):
        verdict = "More of the measures checked here are unfavourable than favourable."
    else:
        verdict = "The measures checked here are evenly balanced."
    return opening + verdict


def _passages(book: EvidenceBook) -> DraftSection | None:
    passages = book.of_kind("document")
    if not passages:
        return None
    claims = []
    for e in passages[:3]:
        sentences = re.split(r"(?<=[.!?])\s+", e.display.strip())
        quote = " ".join(sentences[:2]).strip()
        words = quote.split()
        if len(words) > 45:
            quote = " ".join(words[:45]) + " …"
        where = f"page {e.page}" if e.page else "the document"
        claims.append(_claim("fact", f"From {where}: “{quote}”", e))
    return DraftSection(heading="What the documents say", claims=claims)


def _comparison(book: EvidenceBook, tickers: list[str]) -> list[DraftSection]:
    a, b = _Company(book, tickers[0]), _Company(book, tickers[1])
    groups = (
        ("Growth and profitability", (("revenue_growth", "Revenue growth", True),
                                      ("operating_margin", "Operating margin", True),
                                      ("roe", "Return on equity", True))),
        ("Balance sheet", (("debt_to_equity", "Debt to equity", False),
                           ("interest_cover", "Interest cover", True))),
        ("Valuation", (("pe", "Price to earnings", None), ("ev_ebitda", "EV to EBITDA", None))),
    )  # fmt: skip
    sections = []
    for heading, rows in groups:
        claims, wins = [], {a.name: [], b.name: []}
        for key, label, high_is_good in rows:
            x, y = a[key], b[key]
            if not (x and y):
                continue
            claims.append(
                _claim(
                    "calculation", f"{label}: {x.display} for {a.name} and {y.display} for {b.name}.", x, y
                )
            )
            if high_is_good is not None and x.value != y.value:
                wins[a.name if (x.value > y.value) == high_is_good else b.name].extend([x, y])
        if heading != "Valuation":
            for name, support in wins.items():
                other = b.name if name == a.name else a.name
                if support and not wins[other]:
                    claims.append(
                        _claim("interpretation", f"{name} is ahead on every measure in this group.", *support)
                    )
        elif claims:
            x, y = a["pe"], b["pe"]
            if x and y:
                dearer = a.name if x.value > y.value else b.name
                claims.append(
                    _claim(
                        "interpretation",
                        f"Investors pay more for each dollar of {dearer}'s profit, which usually reflects higher "
                        "growth expectations.",
                        x,
                        y,
                    )
                )
        if claims:
            sections.append(DraftSection(heading=heading, claims=claims))
    return sections


def write_answer(question: str, book: EvidenceBook) -> DraftAnswer:
    text = question.lower()

    def has(*words: str) -> bool:
        return any(w in text for w in words)

    tickers = list(book.names)
    limitations = ["This answer was assembled by fixed rules, not written by a language model."]
    sections: list[DraftSection] = []
    follow_ups: list[str] = []
    documents = _passages(book)
    definitions = book.of_kind("definition")

    asks_meaning = bool(definitions) and has("explain", "what is", "what does", "what do", "mean")
    asks_documents = (
        bool(documents)
        and "research note" not in text
        and has("document", "report say", "annual report", "transcript", "filing", "upload", "passage")
    )

    if asks_documents:
        summary = "These are the passages in your documents that best match the question."
        sections = [documents]
        follow_ups = ["What risks does the document describe?", "What does it say about cash flow?"]
    elif asks_meaning:
        summary = "Here is what the ratio measures" + (", with the latest figures." if tickers else ".")
        own = []
        for d in definitions:
            key = d.label
            for t in tickers[:2]:
                figure = next(
                    (
                        e
                        for e in book.items
                        if e.ticker == t and e.value is not None and e.label.lower() in key.lower()
                    ),
                    None,
                )
                if figure:
                    kind = "fact" if figure.kind == "fact" else "calculation"
                    own.append(
                        _claim(kind, f"{book.names[t]}: {figure.label.lower()} is {figure.display}.", figure)
                    )
        if own:
            sections.append(DraftSection(heading="Latest figures", claims=own))
        follow_ups = [f"Is {book.names[tickers[0]]} expensive against its peers?"] if tickers else []
    elif len(tickers) >= 2:
        sections = _comparison(book, tickers)
        names = [book.names[t] for t in tickers[:2]]
        summary = (
            f"This compares {names[0]} and {names[1]} on growth, profitability, borrowing and valuation, "
            "using the latest reported twelve months."
        )
        if len({book.sectors[t] for t in tickers[:2]}) > 1:
            limitations.append(
                "The companies are in different sectors, so normal margin and debt levels differ between them."
            )
        follow_ups = [f"What are the main risks for {names[0]}?", f"Explain {names[1]}'s latest quarter."]
    elif tickers:
        c = _Company(book, tickers[0])
        good, bad = c.judged()
        summary = _overview(c, good, bad)
        full_note = has("research note")  # reports ask for every section
        if not full_note and has("quarter", "latest result", "earnings"):
            sections += [
                DraftSection(heading="Latest quarter", claims=c.quarter()),
                DraftSection(heading="Margins against a year earlier", claims=c.margins()),
            ]
            growth, period = c["q_revenue_growth"], c["q_revenue"]
            if growth and period:
                summary = f"{c.name}'s revenue {_direction(growth)} in {period.label.split(', ')[1]} from a year earlier."
            follow_ups = [f"What are the main risks for {c.name}?", "Explain the change in profitability."]
        elif not full_note and has("profitab", "margin"):
            sections += [
                DraftSection(heading="Margins against a year earlier", claims=c.margins()),
                DraftSection(heading="Latest twelve months", claims=c.results()),
            ]
            follow_ups = [f"How strong is {c.name}'s balance sheet?", "Summarise the latest quarter."]
        elif not full_note and has("risk", "weak", "concern", "strength", "downside"):
            sections += [
                DraftSection(heading="Weaknesses and risks in the figures", claims=bad),
                DraftSection(heading="Strengths in the figures", claims=good),
            ]
            limitations.append("Only risks visible in the financial figures are covered here.")
            follow_ups = ["Explain the change in profitability.", f"Is {c.name} expensive against its peers?"]
        elif not full_note and has("valu", "expensive", "cheap", "p/e", "multiple"):
            sections.append(DraftSection(heading="Valuation against peers", claims=c.valuation()))
            follow_ups = [f"What are the main risks for {c.name}?"]
        else:
            sections += [
                DraftSection(heading="Latest twelve months", claims=c.results()),
                DraftSection(heading="Balance sheet", claims=c.balance_sheet()),
                DraftSection(heading="Strengths", claims=good),
                DraftSection(heading="Weaknesses", claims=bad),
                DraftSection(heading="Valuation against peers", claims=c.valuation()),
            ]
            follow_ups = ["Explain the latest quarterly results.", "Explain the change in profitability."]
    elif documents:
        summary = "These are the passages in your documents that best match the question."
        sections = [documents]
        follow_ups = ["What risks does the document describe?", "What does it say about cash flow?"]
    elif not definitions:
        return DraftAnswer(
            summary="Name a company or select a document, and I can work from its figures. "
            "For example: “Analyse Haldenmoor's financial health”.",
            sections=[],
            limitations=[*limitations, "No company or document matched this question."],
            follow_ups=["Analyse Haldenmoor's financial health", "Compare HLDN.SIM and QVRA.SIM"],
        )

    if definitions:
        claims = [_claim("fact", f"{d.label}: {d.display}", d) for d in definitions]
        sections.insert(0, DraftSection(heading="What the ratios mean", claims=claims))

    missing = [e.label for e in book.items if e.value is None and e.kind in ("fact", "calculation")]
    if missing:
        limitations.append(f"Not available or not meaningful: {', '.join(dict.fromkeys(missing))}.")
    return DraftAnswer(
        summary=summary,
        sections=[s for s in sections if s.claims],
        limitations=limitations,
        follow_ups=follow_ups,
    )
