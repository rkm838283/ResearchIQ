from fastapi import APIRouter, HTTPException, Depends
from app.config import settings
from app.models.schemas import QuestionRequest
from app.routes.upload import library_dependency, papers, store
from app.services.retrieval import retrieve
from app.services.gemini_service import GeminiService
from app.services.rag_pipeline import build_citations
from app.services.chart_builder import build_chart
from app.services.visual_intent import (
    requests_excerpts,
    requests_diagram,
    requests_graph,
    requests_tables,
    requests_visual,
)
from app.services.visual_selection import (
    has_explicit_visual_location,
    select_figures,
    select_tables,
)
from app.services.auth import current_user_id

router = APIRouter(prefix="/api", tags=["questions"])
gemini = GeminiService()


@router.post("/question")
def ask_question(
    request: QuestionRequest,
    owner_id: str = Depends(current_user_id),
    _library_ready: None = Depends(library_dependency),
):
    user_papers = {
        paper_id: paper for paper_id, paper in papers.items()
        if paper.get("owner_id", "local") == owner_id
    }
    if request.paper_ids:
        if any(paper_id not in user_papers for paper_id in request.paper_ids):
            raise HTTPException(status_code=404, detail="One or more selected papers were not found")
        paper_ids = request.paper_ids
    else:
        paper_ids = list(user_papers)
    if not paper_ids:
        return {
            "answer": "Upload a paper to start asking questions.",
            "citations": [],
            "figures": [],
            "tables": [],
            "chart": None,
            "diagram": None,
            "visual_notice": None,
            "mode": "extractive",
        }
    include_visuals = requests_visual(request.question)
    include_tables = requests_tables(request.question)
    include_graph = requests_graph(request.question)
    include_excerpts = requests_excerpts(request.question)
    try:
        results = retrieve(store, request.question, paper_ids, top_k=5, owner_id=owner_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    titles = {paper_id: paper["title"] for paper_id, paper in user_papers.items()}
    citations = build_citations(results, user_papers)
    source_ids = {
        (citation["paper_id"], citation["page"]): citation["source_id"]
        for citation in citations
    }
    context = [
        {
            **item,
            "source_id": source_ids[(item["paper_id"], item["page"])],
        }
        for item in results
    ]
    try:
        response = gemini.answer_with_diagram(
            request.question,
            context,
            titles,
            include_diagram=requests_diagram(request.question),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    relevant_pages = {
        (item["paper_id"], item["page"])
        for item in results
    }
    figures = []
    tables = []
    matching_tables = []
    all_paper_tables = []
    if include_tables or include_graph:
        for paper_id in paper_ids:
            paper = user_papers.get(paper_id)
            if not paper:
                continue
            for table in paper.get("tables", []):
                chart_table = {
                    **table,
                    "paper_id": paper_id,
                    "title": paper["title"],
                }
                all_paper_tables.append(chart_table)
                if (paper_id, table.get("page")) in relevant_pages:
                    matching_tables.append(chart_table)
    if include_tables:
        tables, table_count = select_tables(
            paper_ids,
            user_papers,
            request.question,
            relevant_pages,
        )
    else:
        table_count = 0

    figure_count = 0
    if include_visuals:
        figures, figure_count = select_figures(
            paper_ids,
            user_papers,
            request.question,
            relevant_pages,
            include_graph,
        )

    chart = None
    if include_graph:
        chart = build_chart(tables, request.question) if tables else None
        if chart is None and has_explicit_visual_location(request.question):
            chart_tables, _chart_table_count = select_tables(
                paper_ids,
                user_papers,
                request.question,
                relevant_pages,
            )
            chart = build_chart(chart_tables, request.question)
        if chart is None and not has_explicit_visual_location(request.question):
            chart = build_chart(matching_tables, request.question)
        if chart is None and not has_explicit_visual_location(request.question):
            chart = build_chart(all_paper_tables, request.question)
    diagram = None if chart or include_graph else response["diagram"]
    visual_notice = None
    if include_graph and chart is None:
        visual_notice = (
            "I couldn’t generate an unambiguous data chart from extractable numeric "
            "tables. Any matching paper figure is shown above; specify a table or page "
            "if you meant a particular data set."
        )
    elif include_tables and not tables:
        visual_notice = (
            "I couldn’t locate an extracted table matching that request. "
            "Try asking for a specific table number or page."
        )
    elif include_visuals and not (figures or chart or diagram):
        visual_notice = (
            "I couldn’t find matching paper passages or an extracted figure to build "
            "this visual. Check the paper’s extraction warnings or specify a figure/page."
        )
    if figure_count > len(figures):
        notice = f"Showing {len(figures)} of {figure_count} matching figures."
        visual_notice = f"{visual_notice} {notice}" if visual_notice else notice
    if table_count > len(tables):
        notice = f"Showing {len(tables)} of {table_count} matching tables."
        visual_notice = f"{visual_notice} {notice}" if visual_notice else notice

    asset_evidence = [
        {
            "paper_id": figure["paper_id"],
            "page": figure["page"],
            "text": figure["caption"] or "Extracted figure from the paper.",
        }
        for figure in figures
    ]
    cited_tables = list(tables)
    if chart:
        cited_tables.extend(
            table for table in all_paper_tables
            if table.get("paper_id") == chart.get("paper_id")
            and table.get("page") == chart.get("page")
            and table not in cited_tables
        )
    asset_evidence.extend(
        {
            "paper_id": table["paper_id"],
            "page": table["page"],
            "text": " | ".join(
                " ".join(str(cell) for cell in row)
                for row in table.get("rows", [])
            )[:500],
        }
        for table in cited_tables
    )
    citations = build_citations(results + asset_evidence, user_papers)
    if not include_excerpts:
        citations = [
            {key: value for key, value in citation.items() if key != "excerpt"}
            for citation in citations
        ]
    return {
        "answer": response["answer"],
        "citations": citations,
        "figures": figures,
        "tables": tables,
        "chart": chart,
        "diagram": diagram,
        "visual_notice": visual_notice,
        "mode": "gemini" if settings.gemini_api_key else "extractive",
        "retrieval_warning": store.last_search_warning,
    }
