"""Writes the fictional Haldenmoor annual report as a PDF, to try the upload feature.

cd backend && PYTHONPATH=. python ../scripts/sample_pdf.py ../samples/haldenmoor-annual-report.pdf
"""

import sys

from app.ai.sample_document import annual_report_pages
from app.providers.demo import DemoProvider
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

title, pages = annual_report_pages(DemoProvider(), "HLDN.SIM")
styles = getSampleStyleSheet()
story = []
for page in pages:
    heading, *rest = page.split("\n", 1)
    story += [Paragraph(heading, styles["Heading1"]), Spacer(1, 12)]
    for block in "".join(rest).strip().split("\n\n"):
        story += [Paragraph(block, styles["BodyText"]), Spacer(1, 8)]
    story.append(PageBreak())
SimpleDocTemplate(sys.argv[1], pagesize=A4, title=title, author="FINVEST AI demo").build(story)
