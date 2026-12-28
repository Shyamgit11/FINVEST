import io

import pytest
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen import canvas

from app.ai.ingestion import CHUNK_CHARS, DocumentError, chunk_pages, clean_pages, extract_pages
from app.core.config import get_settings

V = "/api/v1"


def make_pdf(pages, encrypt=None):
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, encrypt=encrypt)
    for lines in pages:
        for i, line in enumerate(lines):
            c.drawString(60, 780 - i * 16, line)
        c.showPage()
    c.save()
    return buffer.getvalue()


PDF = make_pdf(
    [
        ["Annual report of a test company.", "The company sells garden tools through independent shops."],
        [
            "Liquidity. The revolving credit facility matures in March 2029.",
            "Borrowings fell to 412 million.",
        ],
        ["Legal proceedings. A patent dispute about ladder hinges is pending."],
    ]
)


def upload(client, auth, content=PDF, name="report.pdf", **data):
    return client.post(
        f"{V}/documents",
        files={"file": (name, content, "application/pdf")},
        data={"kind": "Annual report", **data},
        headers=auth,
    )


def test_upload_search_ask_delete(client, auth):
    r = upload(client, auth, title="Garden tools 2025")
    assert r.status_code == 201, r.text
    document = r.json()
    assert document["page_count"] == 3 and document["chunk_count"] == 3
    hits = client.get(f"{V}/documents/search?q=When does the credit facility mature?", headers=auth).json()
    assert hits[0]["page"] == 2 and "2029" in hits[0]["text"]
    a = client.post(
        f"{V}/ai/ask",
        json={
            "question": "What does the document say about patent disputes?",
            "document_ids": [document["id"]],
        },
        headers=auth,
    ).json()["answer"]["analysis"]
    cited = [e for e in a["evidence"] if e["kind"] == "document"]
    assert cited[0]["page"] == 3 and a["verification"]["unverified"] == 0
    assert client.delete(f"{V}/documents/{document['id']}", headers=auth).status_code == 204
    assert client.get(f"{V}/documents/search?q=credit facility", headers=auth).json() == []


def test_unrelated_question_finds_nothing(client, auth):
    upload(client, auth)
    assert client.get(f"{V}/documents/search?q=volcano eruption dinosaurs", headers=auth).json() == []


@pytest.mark.parametrize(
    ("content", "name", "message"),
    [
        (b"", "a.pdf", "empty"),
        (b"MZ\x90\x00 program", "a.pdf", "Upload a PDF"),
        (PDF, "a.exe", "does not end in .pdf"),
        (b"%PDF-1.7 broken", "a.pdf", "could not be read"),
        (b"\xff\xfe\x00bad", "a.txt", "UTF-8"),
        (b"plain\x00text" * 20, "a.txt", "not plain text"),
        (make_pdf([[""]]), "scan.pdf", "OCR"),
        (make_pdf([["Secret text " * 5]], StandardEncryption("pw")), "locked.pdf", "password"),
    ],
)
def test_bad_files_are_refused(client, auth, content, name, message):
    r = upload(client, auth, content, name)
    assert r.status_code == 422 and message in r.json()["error"]["message"], r.text
    assert client.get(f"{V}/documents", headers=auth).json() == []


def test_size_page_and_duplicate_limits(client, auth, monkeypatch):
    assert upload(client, auth).status_code == 201
    assert upload(client, auth).status_code == 409
    with pytest.raises(DocumentError, match="limit is 2"):
        extract_pages(PDF, "a.pdf", 2)
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    assert upload(client, auth, PDF + b"x").json()["error"]["code"] == "file_too_large"


def test_text_files_have_no_page_reference(client, auth):
    text = b"Operator: welcome to the call. Management expects freight costs to ease during spring."
    assert upload(client, auth, text, "call.txt", kind="Earnings call transcript").status_code == 201
    a = client.post(
        f"{V}/ai/ask", json={"question": "What does the transcript say about freight costs?"}, headers=auth
    ).json()["answer"]["analysis"]
    assert a["evidence"][0]["page"] is None


def test_cleaning():
    pages = [
        f"ACME REPORT\nLine {w} about manu-\nfacturing.\nMore {w} text.\nEnd {w}.\nPage {i}"
        for i, w in enumerate("abcd", 1)
    ]
    cleaned = clean_pages(pages)
    assert cleaned[0] == "Line a about manufacturing. More a text. End a."


def test_chunks_stay_on_one_page_and_overlap():
    sentence = "Sentence number {} talks about revenue and costs in detail. "
    pages = ["".join(sentence.format(i) for i in range(60)), "Short page."]
    chunks = chunk_pages(pages)
    assert all(len(c.text) <= CHUNK_CHARS + 200 for c in chunks)
    assert chunks[-1].page == 2 and chunks[-1].text == "Short page."
    assert [c.position for c in chunks] == list(range(len(chunks)))
    first, second = chunks[0].text, chunks[1].text
    assert first[-50:] in second[:250]
    assert "".join(f"number {i} " in " ".join(c.text for c in chunks) and "." for i in range(60)) == "." * 60


def test_long_tables_without_punctuation_are_split():
    chunks = chunk_pages(["1234 " * 2000])
    assert len(chunks) > 5 and all(len(c.text) <= CHUNK_CHARS for c in chunks)
