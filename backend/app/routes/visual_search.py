import logging
from collections import defaultdict

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from PIL import Image

from app.routes.upload import library_dependency, papers, store, _library_lock
from app.services.auth import current_user_id
from app.services import clip_search

router = APIRouter(prefix="/api", tags=["visual search"])


@router.post("/visual-search")
def visual_search(
    text: str = Form("", max_length=500),
    image: UploadFile | None = File(None),
    paper_ids: list[str] = Form(default=[]),
    owner: str = Depends(current_user_id),
    _ready: None = Depends(library_dependency),
):
    text = text.strip()
    if bool(text) == (image is not None):
        raise HTTPException(422, "Provide either a description or an image.")
    query = None
    if image is not None:
        limit = 8 * 1024 * 1024
        data = image.file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, "Choose an image up to 8 MB.")
        try:
            query = clip_search.decode_image(data, query=True)
        except (OSError, ValueError, Image.DecompressionBombError):
            raise HTTPException(422, "Choose a valid JPEG, PNG or WebP up to 16 megapixels.")
    with _library_lock:
        available = {k: p for k, p in papers.items() if p.get("owner_id", "local") == owner}
        if set(paper_ids) - available.keys():
            raise HTTPException(404, "Selected paper not found.")
        selected = {k: available[k] for k in dict.fromkeys(paper_ids)} if paper_ids else available
        records = defaultdict(list)
        if query is not None:
            for record in store.records:
                if record["paper_id"] in selected and record.get("owner_id", "local") == owner:
                    records[record["paper_id"]].append(record)
    if not records and not any(p.get("figures") for p in selected.values()):
        return {"figures": [], "passages": [], "skipped": 0}
    try:
        with clip_search.search_lock:
            return clip_search.search(selected.values(), owner, records, text, query)
    except Exception as exc:
        logging.exception("Visual search failed")
        raise HTTPException(503, "Visual search unavailable. Check the CLIP model download and server logs.") from exc
