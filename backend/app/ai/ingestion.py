"""Document pipeline, steps 1 to 4: validate, extract, clean and chunk. No storage here."""

import io
import re
from collections import Counter
from dataclasses import dataclass

from pypdf import PdfReader

from app.core.errors import AppError

CHUNK_CHARS = 1100
OVERLAP_CHARS = 180


class DocumentError(AppError):
    status_code = 422
    code = "invalid_document"


@dataclass(frozen=True)
class Chunk:
    page: int
    position: int
    text: str


def extract_pages(content: bytes, filename: str, max_pages: int) -> list[str]:
    """Text of each page. The type is decided from the content; the file name only has to agree."""
    if not content:
        raise DocumentError("The file is empty.")
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if content[:1024].lstrip().startswith(b"%PDF-"):
        if suffix != "pdf":
            raise DocumentError("The file content is a PDF but the name does not end in .pdf.")
        return _extract_pdf(content, max_pages)
    if suffix not in ("txt", "md"):
        raise DocumentError("Upload a PDF, .txt or .md file.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentError("The text file is not UTF-8 encoded.") from exc
    if "\x00" in text:
        raise DocumentError("The file is not plain text.")
    return [text]  # plain text has no pages


def _extract_pdf(content: bytes, max_pages: int) -> list[str]:
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted and not reader.decrypt(""):
            raise DocumentError("This PDF is password protected. Remove the password and upload it again.")
        count = len(reader.pages)
        if count > max_pages:
            raise DocumentError(f"The PDF has {count} pages; the limit is {max_pages}.")
        return [page.extract_text() or "" for page in reader.pages]
    except DocumentError:
        raise
    except Exception as exc:  # pypdf raises many types on malformed input
        raise DocumentError("The PDF could not be read. It may be damaged.") from exc


def clean_pages(pages: list[str]) -> list[str]:
    """Join hyphenated words, drop running headers and footers, and normalise white space."""
    split = [[line.strip() for line in page.replace("\x00", "").splitlines()] for page in pages]
    repeated: set[str] = set()
    if len(pages) >= 4:
        edges = Counter(
            re.sub(r"\d+", "#", line)
            for lines in split
            for line in {*[x for x in lines if x][:2], *[x for x in lines if x][-2:]}
        )
        repeated = {line for line, n in edges.items() if n > len(pages) / 2 and len(line) < 120}
    cleaned = []
    for lines in split:
        kept = [x for x in lines if re.sub(r"\d+", "#", x) not in repeated]
        text = "\n".join(kept)
        text = re.sub(r"(\w)-\n(?=[a-z])", r"\1", text)
        text = re.sub(r"\n{2,}", "\u2029", text)
        text = re.sub(r"\s*\n\s*", " ", text)
        text = re.sub(r"[ \t]+", " ", text).replace("\u2029", "\n\n")
        cleaned.append(text.strip())
    return cleaned


def chunk_pages(pages: list[str]) -> list[Chunk]:
    """Split on sentence ends, with overlap. A chunk never crosses a page, so page citations are exact."""
    chunks: list[Chunk] = []
    for number, text in enumerate(pages, start=1):
        sentences: list[str] = []
        for part in re.split(r"(?<=[.!?])\s+|\n\n", text):
            part = part.strip()
            while len(part) > CHUNK_CHARS:  # tables can run on without punctuation
                cut = part.rfind(" ", 0, CHUNK_CHARS)
                cut = cut if cut > 0 else CHUNK_CHARS
                sentences.append(part[:cut])
                part = part[cut:].strip()
            if part:
                sentences.append(part)
        current: list[str] = []
        size = 0
        for sentence in sentences:
            if current and size + len(sentence) > CHUNK_CHARS:
                chunks.append(Chunk(number, len(chunks), " ".join(current)))
                tail: list[str] = []
                kept = 0
                for previous in reversed(current):
                    if kept + len(previous) > OVERLAP_CHARS:
                        break
                    tail.insert(0, previous)
                    kept += len(previous)
                current, size = tail, kept
            current.append(sentence)
            size += len(sentence) + 1
        if current:
            chunks.append(Chunk(number, len(chunks), " ".join(current)))
    return chunks
