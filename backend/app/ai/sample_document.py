"""Writes a fictional annual report from simulated accounts, as sample input for document search."""

from app.ai.evidence import format_value
from app.providers.demo import DemoProvider


def annual_report_pages(provider: DemoProvider, ticker: str) -> tuple[str, list[str]]:
    profile = provider.profile(ticker)
    years = provider.statements(ticker).annual
    now, before = years[-1], years[-2]
    name = profile.name

    def usd(value: float) -> str:
        return format_value(value, "usd")

    def pct(value: float) -> str:
        return f"{value * 100:.1f}%"

    def moved(field: str) -> str:
        change = getattr(now, field) / getattr(before, field) - 1
        return f"{'increased' if change >= 0 else 'decreased'} {pct(abs(change))}"

    gross, gross_before = now.gross_profit / now.revenue, before.gross_profit / before.revenue
    margin, margin_before = now.operating_income / now.revenue, before.operating_income / before.revenue
    pages = [
        f"{name}\nAnnual report {now.label}\n\nThis is a fictional document created for the FINVEST AI demo. "
        f"The company does not exist and every figure is simulated.\n\n{profile.description}",
        f"Results for the year\n\nRevenue {moved('revenue')} to {usd(now.revenue)}, from {usd(before.revenue)} in "
        f"{before.label}. Gross profit was {usd(now.gross_profit)} and operating income was "
        f"{usd(now.operating_income)}. Net income was {usd(now.net_income)}, compared with "
        f"{usd(before.net_income)} in the previous year. Diluted earnings per share were ${now.eps:.2f}.\n\n"
        "The final quarter was the largest of the year because industrial customers placed annual orders "
        "before their own year end.",
        f"Profitability\n\nGross margin was {pct(gross)}, compared with {pct(gross_before)} in {before.label}. "
        f"Operating margin was {pct(margin)}, compared with {pct(margin_before)}. Management attributes the change "
        "in gross margin to product mix and to renegotiated fabrication contracts. Research and development "
        f"spending was {usd(now.research_development)}, or {pct(now.research_development / now.revenue)} of revenue. "
        "Most of it went to the next generation of power-management chips for vehicles.",
        f"Cash flow and borrowing\n\nOperating activities produced {usd(now.operating_cash_flow)} of cash. "
        f"Capital expenditure was {usd(now.capital_expenditure)}, which left free cash flow of "
        f"{usd(now.free_cash_flow)}. The company paid {usd(now.dividends_paid)} in dividends and bought back "
        f"{usd(now.share_repurchases)} of its own shares.\n\nTotal borrowings were {usd(now.total_debt)} at the end "
        f"of the year, against cash of {usd(now.cash)}. The main credit agreement requires interest cover above "
        "four times. The company met this condition throughout the year.",
        "Principal risks\n\nCustomer concentration: a small number of automotive customers account for a large part "
        "of sales, and losing one of them would reduce revenue.\n\nSupply: the company depends on outside "
        "foundries to make its chips. A shortage of capacity could delay deliveries and raise costs.\n\n"
        "Demand cycles: orders for semiconductors rise and fall sharply as customers adjust their "
        "inventories.\n\nRegulation: export controls could restrict sales in some regions.",
        "Outlook\n\nManagement expects demand from industrial customers to stay stable and plans to keep capital "
        "expenditure at a similar share of revenue. It does not give a numerical forecast. New products for "
        "electric vehicles are due to enter production in the second half of the coming year.",
    ]
    return f"{name} annual report {now.label} (fictional sample)", pages
