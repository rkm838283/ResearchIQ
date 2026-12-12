from collections import Counter
from io import BytesIO
from pathlib import Path
from statistics import median
from typing import Dict, List, Tuple

import fitz
from PIL import Image


MIN_TEXT_CHARACTERS_FOR_OCR = 35


def _ocr_table_rows(data: Dict) -> List[List[str]]:
    words = []
    for index, text in enumerate(data.get("text", [])):
        text = text.strip()
        if not text:
            continue
        words.append({
            "text": text,
            "left": int(data["left"][index]),
            "top": int(data["top"][index]),
            "width": int(data["width"][index]),
            "height": int(data["height"][index]),
        })

    lines = []
    for word in sorted(words, key=lambda item: (item["top"], item["left"])):
        center = word["top"] + word["height"] / 2
        line = next(
            (
                line for line in lines
                if abs(line["center"] - center) <= max(12, word["height"] * 0.6)
            ),
            None,
        )
        if line is None:
            lines.append({"center": center, "words": [word]})
        else:
            line["words"].append(word)
            line["center"] = sum(
                item["top"] + item["height"] / 2 for item in line["words"]
            ) / len(line["words"])

    parsed_rows = []
    for line in sorted(lines, key=lambda item: item["center"]):
        line_words = sorted(line["words"], key=lambda item: item["left"])
        if len(line_words) < 2:
            continue
        gap_threshold = max(20, median(word["height"] for word in line_words) * 1.5)
        cells = []
        current_words = [line_words[0]["text"]]
        previous = line_words[0]
        for word in line_words[1:]:
            gap = word["left"] - (previous["left"] + previous["width"])
            if gap >= gap_threshold:
                cells.append(" ".join(current_words))
                current_words = [word["text"]]
            else:
                current_words.append(word["text"])
            previous = word
        cells.append(" ".join(current_words))
        if len(cells) >= 2:
            parsed_rows.append(cells)

    if len(parsed_rows) < 2:
        return []
    column_count = Counter(len(row) for row in parsed_rows).most_common(1)[0][0]
    rows = [row for row in parsed_rows if len(row) == column_count]
    return rows if len(rows) >= 2 else []


def _extract_ocr_table(page: fitz.Page) -> List[List[str]]:
    import pytesseract
    from pytesseract import Output

    from app.services.ocr_service import _configure_tesseract

    from app.config import settings

    _configure_tesseract()
    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    image = Image.open(BytesIO(pixmap.tobytes("png")))
    data = pytesseract.image_to_data(
        image,
        lang=settings.tesseract_lang,
        output_type=Output.DICT,
    )
    return _ocr_table_rows(data)


def extract_tables(pdf_path: Path) -> Tuple[List[Dict], List[str]]:
    tables = []
    warnings = []
    from app.services.ocr_service import ocr_available

    can_ocr = ocr_available()
    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document):
            try:
                page_text = page.get_text("text").strip()
                page_tables = page.find_tables()
                if not page_tables.tables:
                    try:
                        page_tables = page.find_tables(strategy="text")
                    except (TypeError, ValueError):
                        pass
                page_table_count = 0
                for table in page_tables.tables:
                    rows = [
                        [str(cell or "").strip() for cell in row]
                        for row in table.extract()
                    ]
                    rows = [row for row in rows if any(row)]
                    if rows:
                        tables.append({
                            "index": len(tables),
                            "page": page_index + 1,
                            "rows": rows,
                        })
                        page_table_count += 1
                if (
                    can_ocr
                    and page_table_count == 0
                    and len(page_text) < MIN_TEXT_CHARACTERS_FOR_OCR
                ):
                    rows = _extract_ocr_table(page)
                    if rows:
                        tables.append({
                            "index": len(tables),
                            "page": page_index + 1,
                            "rows": rows,
                            "source": "ocr",
                        })
            except Exception as exc:
                warnings.append(
                    f"Table extraction failed on page {page_index + 1}: {exc}"
                )
    return tables, warnings
