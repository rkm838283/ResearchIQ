import mimetypes
import re
from app.services.bibliography import formats, references, publication, doi_in
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import Response
from app.routes.upload import library_dependency, papers, store
from app.services.storage import repository
from app.services.auth import current_user_id
from app.services.file_storage import file_storage

router = APIRouter(prefix="/api/papers", tags=["papers"])


@router.get("")
def list_papers(
    owner_id: str = Depends(current_user_id),
    _library_ready: None = Depends(library_dependency),
):
    return {
        "papers": [
            paper for paper in papers.values()
            if paper.get("owner_id", "local") == owner_id
        ]
    }


@router.get("/{paper_id}")
def get_paper(
    paper_id: str,
    owner_id: str = Depends(current_user_id),
    _library_ready: None = Depends(library_dependency),
):
    paper = papers.get(paper_id)
    if not paper or paper.get("owner_id", "local") != owner_id:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper


@router.get("/{paper_id}/pdf")
def source_pdf(paper: dict = Depends(get_paper), owner: str = Depends(current_user_id)):
    key = paper.get("pdf_storage_key") or file_storage.paper_key(paper["id"], owner)
    try:
        data = file_storage.read_bytes(key)
    except FileNotFoundError:
        raise HTTPException(404, "Original PDF unavailable")
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": 'inline; filename="source.pdf"', "Cache-Control": "private, no-store",
    })


@router.get("/{paper_id}/bibliography")
def bibliography(paper: dict = Depends(get_paper), owner: str = Depends(current_user_id)):
    key = paper.get("text_storage_key") or file_storage.text_key(paper["id"], owner)
    try:
        text = file_storage.read_bytes(key).decode("utf-8", errors="replace")
    except FileNotFoundError:
        text = ""
    parts = re.split(r"(?m)^\[Page (\d+)\]\r?\n", text)
    pages = [{"page": int(n), "text": content} for n, content in zip(parts[1::2], parts[2::2])]
    details = publication(paper["title"], paper.get("authors"), paper.get("filename") or "document.pdf",
                          pages[0]["text"] if pages else "")
    for field in details:
        if paper.get(field):
            details[field] = paper[field]
    refs = references(pages)
    for ref in refs:
        ref["doi"] = doi_in(ref["text"])
    return {**details, **formats({**details, "id": paper["id"]}), "references": refs}


@router.get("/{paper_id}/figures/{figure_index}")
def get_figure(
    paper_id: str,
    figure_index: int,
    owner_id: str = Depends(current_user_id),
    _library_ready: None = Depends(library_dependency),
):
    paper = papers.get(paper_id)
    if not paper or paper.get("owner_id", "local") != owner_id:
        raise HTTPException(status_code=404, detail="Paper not found")
    figures = paper.get("figures", [])
    if figure_index < 0 or figure_index >= len(figures):
        raise HTTPException(status_code=404, detail="Figure not found")
    figure = figures[figure_index]
    object_key = figure.get("storage_key") or file_storage.figure_key(
        paper_id,
        owner_id,
        figure["filename"],
    )
    try:
        image_bytes = file_storage.read_bytes(object_key)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Figure file not found") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    media_type = mimetypes.guess_type(figure["filename"])[0] or "application/octet-stream"
    return Response(content=image_bytes, media_type=media_type)


@router.delete("/{paper_id}")
def delete_paper(
    paper_id: str,
    owner_id: str = Depends(current_user_id),
    _library_ready: None = Depends(library_dependency),
):
    paper = papers.get(paper_id)
    if not paper or paper.get("owner_id", "local") != owner_id:
        raise HTTPException(status_code=404, detail="Paper not found")
    repository.delete_paper(paper_id, owner_id=owner_id)
    papers.pop(paper_id)
    store.remove(paper_id, owner_id=owner_id)
    return {"message": "Paper removed"}
