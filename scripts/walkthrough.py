"""Browser check of the running app: visits every page, uses the main features and saves screenshots.

    pip install playwright && playwright install chromium
    python scripts/walkthrough.py --url http://localhost:5173 --out docs/screenshots

Exits with an error on a browser console error, a failed API call, sideways page scrolling or a missing result.
"""

import argparse
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

PAGES = ["Overview", "Markets", "Portfolio", "AI Analyst", "Stock Screener", "Financial Statements",
         "Risk Analytics", "Research Reports", "Watchlist", "Settings"]  # fmt: skip


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:5173")
    parser.add_argument("--out", type=Path, default=Path("docs/screenshots"))
    parser.add_argument("--chrome", help="Path to a Chrome or Chromium binary")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chrome)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        page = context.new_page()
        watch(page, problems)

        def settle(target: Page = page) -> None:
            target.wait_for_load_state("networkidle")
            expect(target.get_by_role("status", name="Loading")).to_have_count(0)
            target.wait_for_timeout(250)

        def shot(name: str, target: Page = page, full: bool = False) -> None:
            target.screenshot(path=args.out / f"{name}.png", full_page=full)

        def no_sideways_scroll(where: str, target: Page = page) -> None:
            extra = target.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            if extra > 0:
                problems.append(f"{where}: page scrolls sideways by {extra}px")

        def open_page(name: str) -> None:
            page.get_by_role("navigation", name="Main").get_by_role("link", name=name, exact=True).click()
            settle()

        page.goto(args.url)
        expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
        settle()
        shot("sign-in")
        page.get_by_role("button", name="Explore with sample data").click()
        expect(page.get_by_role("heading", name="Overview")).to_be_visible()
        settle()
        shot("overview")
        shot("overview-full", full=True)

        for name in PAGES[1:]:
            open_page(name)
            expect(page.get_by_role("heading", name=name, level=1)).to_be_visible()
            no_sideways_scroll(name)
            shot(name.lower().replace(" ", "-"), full=True)

        # Search shortcut opens a company
        page.keyboard.press("Control+k")
        page.get_by_role("combobox", name="Search companies and pages").fill("hldn")
        page.get_by_role("option").first.wait_for()
        shot("command-bar")
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name="Haldenmoor Semiconductor")).to_be_visible()
        settle()
        page.locator("dl > div", has_text="Price to earnings").first.get_by_role("button").hover()
        page.wait_for_timeout(400)
        shot("company")
        page.mouse.move(0, 0)
        for tab in ("Financial performance", "Valuation against peers", "News"):
            page.get_by_role("tab", name=tab).click()
            settle()
            shot("company-" + tab.split()[0].lower(), full=True)

        # Buy, see it in the ledger, and get stopped from overselling
        open_page("Portfolio")
        page.get_by_role("button", name="Add transaction").click()
        dialog = page.get_by_role("dialog")
        dialog.get_by_role("combobox", name="Company").fill("wendelin")
        page.get_by_role("option").first.click()
        dialog.get_by_label("Shares").fill("10")
        dialog.get_by_role("button", name="use $").click()
        shot("transaction")
        dialog.get_by_role("button", name="Add transaction").click()
        expect(dialog).to_have_count(0)
        expect(page.get_by_role("link", name="WNDL.SIM")).to_be_visible()
        page.get_by_role("button", name="Add transaction").click()
        dialog.get_by_role("button", name="Sell").click()
        dialog.get_by_role("combobox", name="Company").fill("wendelin")
        page.get_by_role("option").first.click()
        dialog.get_by_label("Shares").fill("999")
        dialog.get_by_label("Price per share").fill("5")
        with ignoring(problems, "409"):
            dialog.get_by_role("button", name="Add transaction").click()
            expect(dialog.get_by_role("alert")).to_contain_text("only 10 held")
        page.keyboard.press("Escape")
        for tab in ("Performance", "Transactions", "Compare portfolios"):
            page.get_by_role("tab", name=tab).click()
            settle()
            shot("portfolio-" + tab.split()[0].lower(), full=True)

        # Screener
        open_page("Stock Screener")
        page.get_by_label("Return on equity from").fill("20")
        expect(page.get_by_text(" of 24 companies match")).to_be_visible()
        page.get_by_role("button", name="Save filter").click()
        page.get_by_label("Name", exact=True).fill("High ROE")
        page.get_by_role("dialog").get_by_role("button", name="Save filter").click()
        expect(page.get_by_role("button", name="High ROE", exact=True)).to_be_visible()
        settle()
        shot("screener-filtered")

        # Statement download
        open_page("Financial Statements")
        with page.expect_download() as download:
            page.get_by_role("button", name="Download CSV").click()
        assert "Revenue" in Path(download.value.path()).read_text()

        # Risk controls
        open_page("Risk Analytics")
        page.get_by_role("button", name="99%").click()
        expect(page.get_by_text("99% confidence, one trading day")).to_be_visible()

        # Analyst with a follow-up
        open_page("AI Analyst")
        page.get_by_role("button", name="Analyse Haldenmoor’s financial health").click()
        expect(page.get_by_text("claims match their sources")).to_be_visible()
        page.wait_for_timeout(4500)  # let the notice from the last step close
        page.wait_for_timeout(300)
        shot("analyst")
        box = page.get_by_role("textbox", name="Your question")
        box.fill("Explain its latest quarterly results")
        box.press("Enter")
        expect(page.get_by_role("heading", name="Latest quarter", exact=True)).to_be_visible()
        box.fill("What does the annual report say about supply risk?")
        box.press("Enter")
        expect(page.get_by_role("heading", name="What the documents say")).to_be_visible()
        settle()
        shot("analyst-documents")

        # Upload, search and note
        open_page("Research Reports")
        page.get_by_role("combobox", name="Company").fill("trevannic")
        page.get_by_role("option").first.click()
        page.get_by_role("button", name="Write note").click()
        expect(page.get_by_role("heading", name="Trevannic Beverages: research note")).to_be_visible()
        settle()
        shot("report", full=True)
        page.goto(f"{args.url}/reports?tab=documents")
        settle()
        with tempfile.TemporaryDirectory() as folder:
            transcript = Path(folder) / "spring-call.txt"
            transcript.write_text("Operator: welcome. Management said freight costs should ease in spring.")
            page.get_by_label("File", exact=True).set_input_files(transcript)
            page.get_by_role("button", name="Upload document").click()
            expect(page.get_by_text("spring-call", exact=True)).to_be_visible()
        page.get_by_role("searchbox", name="Search inside your documents").fill("freight costs")
        page.get_by_role("button", name="Search", exact=True).click()
        expect(page.get_by_text("Management said freight costs should ease")).to_be_visible()
        settle()
        shot("documents")

        # Session survives a reload
        page.reload()
        expect(page.get_by_role("heading", name="Research Reports")).to_be_visible()

        # Phone and tablet widths
        for label, width, height in (("mobile", 390, 844), ("tablet", 820, 1180)):
            page.set_viewport_size({"width": width, "height": height})
            for path in ("/", "/markets", "/companies/HLDN.SIM", "/portfolio", "/analyst", "/screener", "/statements",
                         "/risk", "/reports", "/watchlist", "/settings"):  # fmt: skip
                page.goto(args.url + path)
                settle()
                no_sideways_scroll(f"{label} {path}")
                name = path.strip("/").split("/")[0] or "overview"
                shot(f"{label}-{name}", full=label == "mobile" and name in ("company", "risk"))
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(args.url)
        settle()
        page.get_by_role("button", name="Open menu").click()
        page.get_by_role("navigation", name="Main").get_by_role("link", name="Watchlist").click()
        expect(page.get_by_role("heading", name="Watchlist", level=1)).to_be_visible()

        with ignoring(problems, "401"):
            page.get_by_role("button", name="Sign out").click()
            expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
        browser.close()

    for problem in problems:
        print("PROBLEM", problem)
    print("Walkthrough finished with", len(problems), "problems")
    return 1 if problems else 0


class ignoring:
    """Drops problems that mention an expected HTTP status while the block runs."""

    def __init__(self, problems: list[str], status: str) -> None:
        self.problems, self.status = problems, status

    def __enter__(self) -> None:
        self.start = len(self.problems)

    def __exit__(self, *_) -> None:
        self.problems[self.start :] = [x for x in self.problems[self.start :] if self.status not in x]


def watch(page: Page, problems: list[str]) -> None:
    def on_console(message) -> None:
        # A visitor without a session gets a 401 from the first refresh; that is the normal sign-in path.
        if message.type == "error" and "/auth/refresh" not in str(message.location):
            problems.append(f"console: {message.text} {message.location.get('url', '')}")

    page.on("console", on_console)
    page.on("pageerror", lambda error: problems.append(f"page error: {error}"))
    page.on("response", lambda r: problems.append(f"{r.status} {r.url}") if r.status >= 500 else None)


if __name__ == "__main__":
    sys.exit(main())
