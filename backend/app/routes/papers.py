import mimetypes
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
