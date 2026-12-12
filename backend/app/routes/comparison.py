from fastapi import APIRouter, HTTPException, Depends
from app.models.schemas import ComparisonRequest
from app.routes.upload import library_dependency, papers, store
from app.services.retrieval import retrieve
from app.services.gemini_service import GeminiService
from app.services.auth import current_user_id

router = APIRouter(prefix="/api", tags=["comparison"])
gemini = GeminiService()


@router.post("/compare")
def compare(
    request: ComparisonRequest,
    owner_id: str = Depends(current_user_id),
    _library_ready: None = Depends(library_dependency),
):
    user_papers = {
        paper_id: paper for paper_id, paper in papers.items()
        if paper.get("owner_id", "local") == owner_id
    }
    if any(paper_id not in user_papers for paper_id in request.paper_ids):
        raise HTTPException(status_code=404, detail="One or more selected papers were not found")
    selected = [user_papers[paper_id] for paper_id in request.paper_ids]
    if len(selected) < 2:
        return {
            "aspect": request.aspect,
            "comparison": "Select at least two papers to compare.",
            "papers": selected,
        }
    try:
        context = retrieve(
            store,
            request.aspect,
            request.paper_ids,
            top_k=12,
            owner_id=owner_id,
        )
        comparison = gemini.compare(request.aspect, context, selected)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "aspect": request.aspect,
        "comparison": comparison,
        "papers": selected,
    }
