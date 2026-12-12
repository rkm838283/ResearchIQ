import re
from pathlib import Path
from typing import Dict, List, Tuple

import fitz


CAPTION_PATTERN = re.compile(
    r"(?im)^\s*(?:figure|fig\.|chart)\s*\d+[^:\n.]*[:.]?\s*[^\n]*"
)

MIN_VECTOR_WIDTH = 70
MIN_VECTOR_HEIGHT = 50
MIN_VECTOR_PAGE_RATIO = 0.015
MAX_VECTOR_PAGE_RATIO = 0.7
VECTOR_MERGE_GAP = 8


def _vector_figure_regions(page: fitz.Page) -> List[fitz.Rect]:
    if not hasattr(page, "rect") or not hasattr(page, "get_drawings"):
        return []
    page_area = page.rect.width * page.rect.height
    regions = []
    for drawing in page.get_drawings():
        rect = fitz.Rect(drawing["rect"])
        if rect.width < MIN_VECTOR_WIDTH or rect.height < MIN_VECTOR_HEIGHT:
            continue
        regions.append(rect)

    merged = []
    for region in regions:
        candidate = fitz.Rect(region)
        changed = True
        while changed:
            changed = False
            for index, existing in enumerate(merged):
                expanded = fitz.Rect(
                    existing.x0 - VECTOR_MERGE_GAP,
                    existing.y0 - VECTOR_MERGE_GAP,
                    existing.x1 + VECTOR_MERGE_GAP,
                    existing.y1 + VECTOR_MERGE_GAP,
                )
                if expanded.intersects(candidate):
                    candidate |= existing
                    merged.pop(index)
                    changed = True
                    break
        merged.append(candidate)

    return [
        region
        for region in merged
        if MIN_VECTOR_PAGE_RATIO <= region.width * region.height / page_area
        <= MAX_VECTOR_PAGE_RATIO
    ]


def extract_figures(
    pdf_path: Path, paper_id: str, output_dir: Path
) -> Tuple[List[Dict], List[str]]:
    paper_dir = output_dir / paper_id
    paper_dir.mkdir(parents=True, exist_ok=True)
    figures = []
    warnings = []

    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document):
            try:
                page_text = page.get_text("text")
                captions = CAPTION_PATTERN.findall(page_text)
                seen_xrefs = set()
                page_figure_count = 0
                for image_info in page.get_images(full=True):
                    xref = image_info[0]
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    image = document.extract_image(xref)
                    if image["width"] < 100 or image["height"] < 80:
                        continue
                    extension = re.sub(r"[^a-zA-Z0-9]", "", image.get("ext", "png")) or "png"
                    figure_index = len(figures)
                    filename = f"page-{page_index + 1}-image-{figure_index + 1}.{extension}"
                    (paper_dir / filename).write_bytes(image["image"])
                    figures.append({
                        "index": figure_index,
                        "page": page_index + 1,
                        "filename": filename,
                        "width": image["width"],
                        "height": image["height"],
                        "caption": captions[page_figure_count].strip()
                        if page_figure_count < len(captions) else "",
                        "source": "embedded",
                    })
                    page_figure_count += 1

                for vector_index, region in enumerate(_vector_figure_regions(page), start=1):
                    figure_index = len(figures)
                    filename = f"page-{page_index + 1}-vector-{vector_index}.png"
                    pixmap = page.get_pixmap(
                        matrix=fitz.Matrix(2, 2),
                        clip=region,
                        alpha=False,
                    )
                    pixmap.save(paper_dir / filename)
                    figures.append({
                        "index": figure_index,
                        "page": page_index + 1,
                        "filename": filename,
                        "width": pixmap.width,
                        "height": pixmap.height,
                        "caption": captions[page_figure_count].strip()
                        if page_figure_count < len(captions) else "",
                        "source": "vector",
                    })
                    page_figure_count += 1
            except Exception as exc:
                warnings.append(
                    f"Figure extraction failed on page {page_index + 1}: {exc}"
                )
    return figures, warnings
