from pathlib import Path
from typing import Dict
from PyPDF2 import PdfReader
from app.services.bibliography import xmp_fields

from app.services.ocr_service import ocr_available, ocr_page


def extract_pdf(path: Path) -> Dict:
    reader = PdfReader(str(path))
    pages = []
    ocr_pages = 0
    warnings = []
    needs_ocr = []
    for index, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            text = ""
            warnings.append(
                f"Text extraction failed on page {index}: {type(exc).__name__}."
            )
        text = text.strip()
        pages.append({"page": index, "text": text})
        if len(text) < 35:
            needs_ocr.append(index - 1)

    if needs_ocr:
        if not ocr_available():
            warnings.append(
                "Some pages have no selectable text, but Tesseract OCR is unavailable. "
                "Install Tesseract or set TESSERACT_CMD to enable OCR."
            )
        else:
            for page_index in needs_ocr:
                try:
                    text = ocr_page(path, page_index)
                except Exception as exc:
                    warnings.append(
                        f"OCR failed on page {page_index + 1}: {exc}"
                    )
                    continue
                if text:
                    pages[page_index]["text"] = text
                    ocr_pages += 1

    metadata = reader.metadata or {}
    if isinstance(metadata, dict):
        metadata_title = metadata.get("/Title") or metadata.get("title")
        metadata_author = metadata.get("/Author") or metadata.get("author")
    else:
        metadata_title = getattr(metadata, "title", None)
        metadata_author = getattr(metadata, "author", None)
    fields = dict(metadata) if isinstance(metadata, dict) else {}
    if hasattr(reader, "trailer"):
        try:
            root = reader.trailer["/Root"]
            if "/Metadata" in root:
                fields.update(xmp_fields(root["/Metadata"].get_data()))
        except Exception:
            warnings.append("Embedded publication metadata could not be read.")
    title = str(fields.get("title") or metadata_title or path.stem).strip()
    author = str(metadata_author or "").strip()
    return {
        "publication_metadata": fields,
        "title": title,
        "authors": [author] if author else [],
        "page_count": len(reader.pages),
        "pages": pages,
        "ocr_pages": ocr_pages,
        "warnings": warnings,
    }
