"""
Extracts plain text from an uploaded contract file (PDF, Word .docx or .txt).
Files are read in memory and never stored. No AI is involved, so extraction uses no API quota.
Photos and scanned PDFs are not supported on purpose: reading them would mean sending an image
with unmasked personal data (names, ID numbers) to an external OCR service.
"""
import io
import re
from pathlib import PurePath

import pdfplumber
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB
SUPPORTED_SUFFIXES = (".pdf", ".docx", ".txt")


class ExtractionError(ValueError):
    """An extraction problem with a user-facing Turkish message and the HTTP status to return."""

    def __init__(self, message, status_code=422):
        super().__init__(message)
        self.status_code = status_code


def extract_text(filename, data):
    """Returns the text of the file. Raises ExtractionError with a message for the user."""
    suffix = PurePath(filename or "").suffix.lower()
    if suffix == ".doc":
        raise ExtractionError(
            "Eski Word biçimi (.doc) desteklenmiyor. Dosyayı Word’de açıp .docx olarak kaydedin "
            "ya da metni kopyalayıp yapıştırın.",
            status_code=415,
        )
    if suffix not in SUPPORTED_SUFFIXES:
        raise ExtractionError(
            "Yalnızca PDF, Word (.docx) ve metin (.txt) dosyaları yüklenebilir.", status_code=415
        )
    if len(data) > MAX_FILE_BYTES:
        raise ExtractionError("Dosya çok büyük. En fazla 5 MB’lık bir dosya yükleyin.", status_code=413)

    try:
        if suffix == ".pdf":
            text = _text_from_pdf(data)
        elif suffix == ".docx":
            text = _text_from_docx(data)
        else:
            text = _text_from_txt(data)
    except Exception as error:
        raise ExtractionError(
            "Dosya okunamadı. Dosyanın bozuk olmadığından emin olun ya da metni kopyalayıp yapıştırın."
        ) from error

    text = _tidy(text)
    if not text:
        if suffix == ".pdf":
            raise ExtractionError(
                "Bu PDF’te metin bulunamadı. Taranmış (fotoğraf olarak kaydedilmiş) bir belge olabilir; "
                "metni kopyalayıp yapıştırmayı deneyin."
            )
        raise ExtractionError("Dosyada metin bulunamadı.")
    return text


def _text_from_pdf(data):
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _text_from_docx(data):
    """Reads paragraphs and tables in document order (some templates put clauses in tables)."""
    document = Document(io.BytesIO(data))
    lines = []
    for element in document.element.body.iterchildren():
        if element.tag.endswith("}p"):
            lines.append(Paragraph(element, document).text)
        elif element.tag.endswith("}tbl"):
            for row in Table(element, document).rows:
                cells = []
                for cell in row.cells:
                    text = cell.text.strip()
                    if text and text not in cells:  # merged cells repeat their text
                        cells.append(text)
                lines.append("  ".join(cells))
    return "\n".join(lines)


def _text_from_txt(data):
    # Old Windows editors may save Turkish text as cp1254 instead of UTF-8.
    for encoding in ("utf-8-sig", "cp1254"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("txt", data, 0, 1, "unknown encoding")


def _tidy(text):
    """Normalizes line endings, trims spaces and collapses long runs of empty lines."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()