from io import BytesIO
from pathlib import Path

from PIL import Image
import pytesseract


class OCRUnavailableError(RuntimeError):
    pass


def _configure_tesseract() -> None:
    from app.config import settings

    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd


def ocr_available() -> bool:
    _configure_tesseract()
    try:
        pytesseract.get_tesseract_version()
    except (pytesseract.pytesseract.TesseractNotFoundError, OSError):
        return False
    return True


def ocr_page(pdf_path: Path, page_index: int) -> str:
    import fitz

    from app.config import settings

    _configure_tesseract()
    with fitz.open(pdf_path) as document:
        page = document.load_page(page_index)
        pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        image = Image.open(BytesIO(pixmap.tobytes("png")))
        return pytesseract.image_to_string(
            image,
            lang=settings.tesseract_lang,
        ).strip()
