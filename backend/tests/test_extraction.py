from app.services.chunker import chunk_pages
from app.services import pdf_extractor


def test_chunk_pages():
    pages = [{"page": 1, "text": "A" * 1000}]
    chunks = chunk_pages(pages, chunk_size=400, overlap=50)
    assert len(chunks) == 3
    assert all(chunk["page"] == 1 for chunk in chunks)


def test_scanned_page_uses_ocr(monkeypatch, tmp_path):
    class Page:
        def extract_text(self):
            return ""

    class Metadata:
        title = "Scanned paper"
        author = None

    class Reader:
        pages = [Page()]
        metadata = Metadata()

    monkeypatch.setattr(pdf_extractor, "PdfReader", lambda _path: Reader())
    monkeypatch.setattr(pdf_extractor, "ocr_available", lambda: True)
    monkeypatch.setattr(pdf_extractor, "ocr_page", lambda _path, _index: "Recognized study text")

    extracted = pdf_extractor.extract_pdf(tmp_path / "scanned.pdf")

    assert extracted["pages"][0]["text"] == "Recognized study text"
    assert extracted["ocr_pages"] == 1
    assert extracted["warnings"] == []


def test_scanned_page_reports_missing_tesseract(monkeypatch, tmp_path):
    class Page:
        def extract_text(self):
            return ""

    class Metadata:
        title = None
        author = None

    class Reader:
        pages = [Page()]
        metadata = Metadata()

    monkeypatch.setattr(pdf_extractor, "PdfReader", lambda _path: Reader())
    monkeypatch.setattr(pdf_extractor, "ocr_available", lambda: False)

    extracted = pdf_extractor.extract_pdf(tmp_path / "scanned.pdf")

    assert extracted["ocr_pages"] == 0
    assert any("Tesseract OCR is unavailable" in warning for warning in extracted["warnings"])
