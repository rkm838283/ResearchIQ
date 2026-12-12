from typing import Iterable, List


def chunk_pages(pages: Iterable[dict], chunk_size: int = 900, overlap: int = 150) -> List[dict]:
    chunks = []
    for page in pages:
        text = page.get("text", "")
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunks.append({"text": text[start:end], "page": page["page"]})
            if end >= len(text):
                break
            start = end - overlap
    return chunks
