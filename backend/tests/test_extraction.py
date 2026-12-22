import io

import pytest
from docx import Document

from app.extraction import MAX_FILE_BYTES, ExtractionError, extract_text


def make_pdf(text=None):
    """Builds a minimal one-page PDF in memory; without text it imitates a scanned page."""
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode() if text else b""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = io.BytesIO()
    pdf.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(pdf.tell())
        pdf.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = pdf.tell()
    pdf.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        pdf.write(f"{offset:010d} 00000 n \n".encode())
    pdf.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return pdf.getvalue()


def make_docx():
    document = Document()
    document.add_paragraph("GENEL KOŞULLAR")
    document.add_paragraph("1- Kiracı, kiralananı özenle kullanmak zorundadır.")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "2-"
    table.rows[0].cells[1].text = "Kira bedeli her ayın 5’inde ödenir."
    document.add_paragraph("3- Kiracı alt kiraya veremez.")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_txt_utf8():
    assert extract_text("sozlesme.txt", "1- Kiracı özenle kullanır.".encode("utf-8")) == "1- Kiracı özenle kullanır."


def test_txt_windows_turkish_encoding():
    # Old Windows editors save Turkish text as cp1254; ş, ğ, ı must survive.
    assert extract_text("sozlesme.txt", "Kiracı şuna uyar: ğüşıöç".encode("cp1254")) == "Kiracı şuna uyar: ğüşıöç"


def test_docx_keeps_tables_in_document_order():
    lines = extract_text("sozlesme.docx", make_docx()).split("\n")
    assert lines == [
        "GENEL KOŞULLAR",
        "1- Kiracı, kiralananı özenle kullanmak zorundadır.",
        "2-  Kira bedeli her ayın 5’inde ödenir.",
        "3- Kiracı alt kiraya veremez.",
    ]


def test_pdf_with_text():
    assert extract_text("sozlesme.pdf", make_pdf("1- Kiraci evi ozenle kullanir.")) == "1- Kiraci evi ozenle kullanir."


def test_scanned_pdf_is_explained():
    with pytest.raises(ExtractionError, match="Taranmış"):
        extract_text("tarama.pdf", make_pdf())


@pytest.mark.parametrize(
    ("filename", "status"),
    [("eski.doc", 415), ("foto.jpg", 415), ("adsiz", 415)],
)
def test_unsupported_files_are_rejected(filename, status):
    with pytest.raises(ExtractionError) as error:
        extract_text(filename, b"data")
    assert error.value.status_code == status


def test_too_large_file_is_rejected():
    with pytest.raises(ExtractionError) as error:
        extract_text("buyuk.txt", b"a" * (MAX_FILE_BYTES + 1))
    assert error.value.status_code == 413


def test_corrupt_file_gets_a_clear_message():
    with pytest.raises(ExtractionError, match="okunamadı"):
        extract_text("bozuk.docx", b"this is not a docx file")



def test_docx_keeps_word_list_numbers_and_capitals_formatting():
    # Many Word templates number clauses with Word's list feature, so the numbers are not part of the
    # text, and type headings in lower case shown as capitals. The splitter needs both.
    document = Document()
    document.add_paragraph().add_run("genel koşullar").font.all_caps = True
    document.add_paragraph("Kiracı, kiralananı özenle kullanmak zorundadır.", style="List Number")
    document.add_paragraph("Kiracı alt kiraya veremez.", style="List Number")
    buffer = io.BytesIO()
    document.save(buffer)

    assert extract_text("sozlesme.docx", buffer.getvalue()).split("\n") == [
        "GENEL KOŞULLAR",
        "1- Kiracı, kiralananı özenle kullanmak zorundadır.",
        "2- Kiracı alt kiraya veremez.",
    ]