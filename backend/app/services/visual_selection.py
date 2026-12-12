import re
from typing import Dict, Iterable, List, Set, Tuple


_REQUEST_WORDS = {
    "about", "all", "chart", "create", "diagram", "draw", "figure", "figures",
    "generate", "graph", "graphs", "image", "images", "illustration", "make",
    "paper", "please", "show", "visual", "visualization", "what", "which",
    "with", "from", "research", "study", "available", "related", "the", "this",
    "these", "those", "me", "of", "in", "on", "and", "or", "any", "every",
    "each", "picture", "pictures", "chart", "charts", "table", "tables",
}


def _terms(text: str) -> Set[str]:
    terms = set()
    for term in re.findall(r"[a-z0-9]+", text.lower()):
        if len(term) <= 2 or term in _REQUEST_WORDS:
            continue
        if term.endswith("ies") and len(term) > 4:
            term = term[:-3] + "y"
        elif term.endswith("s") and len(term) > 3:
            term = term[:-1]
        terms.add(term)
    return terms


def _requested_numbers(question: str, kind: str) -> List[int]:
    nouns = {
        "figure": r"(?:fig(?:ure)?s?|images?|pictures?|charts?|graphs?)",
        "table": r"tables?",
    }[kind]
    return [
        int(number)
        for number in re.findall(
            rf"\b{nouns}\.?\s*(?:no\.?|number|#)?\s*(\d+)\b",
            question,
            re.IGNORECASE,
        )
    ]


def _requested_pages(question: str) -> List[int]:
    return [
        int(number) for number in re.findall(
            r"\b(?:pages?|p\.)\s*(?:no\.?|#)?\s*(\d+)\b",
            question,
            re.I,
        )
    ]


def has_explicit_visual_location(question: str) -> bool:
    return bool(_requested_numbers(question, "table") or _requested_pages(question))


def _wants_all(question: str, kind: str) -> bool:
    nouns = {
        "figure": r"(?:figures|images|pictures|charts|graphs)",
        "table": r"tables",
    }[kind]
    singular_nouns = {
        "figure": r"(?:figure|image|picture|chart|graph)",
        "table": r"table",
    }[kind]
    return bool(re.search(
        rf"\b(?:all|every|each)\s+(?:the\s+)?{singular_nouns}s?\b",
        question,
        re.I,
    )) or bool(
        re.search(rf"\b{nouns}\b", question, re.I)
    )


def _figure_number(caption: str) -> int | None:
    match = re.search(
        r"\b(?:fig(?:ure)?|image|picture|chart|graph)\s*\.?\s*(\d+)\b",
        caption,
        re.I,
    )
    return int(match.group(1)) if match else None


def select_figures(
    paper_ids: Iterable[str],
    papers: Dict[str, dict],
    question: str,
    relevant_pages: Set[Tuple[str, int]],
    include_graph: bool,
    limit: int = 12,
) -> Tuple[List[dict], int]:
    figures = []
    for paper_id in paper_ids:
        paper = papers.get(paper_id)
        if not paper:
            continue
        for position, figure in enumerate(paper.get("figures", [])):
            if not isinstance(figure, dict):
                continue
            raw_index = figure.get("index", position)
            index = raw_index if isinstance(raw_index, int) else position
            page = figure.get("page")
            if not isinstance(page, int) or page < 1:
                continue
            figures.append({
                "paper_id": paper_id,
                "title": paper["title"],
                "page": page,
                "caption": figure.get("caption", ""),
                "url": figure.get("url") or f"/api/papers/{paper_id}/figures/{index}",
                "index": index,
            })

    if not figures:
        return [], 0

    requested_numbers = _requested_numbers(question, "figure")
    requested_pages = _requested_pages(question)
    question_terms = _terms(question)

    if requested_numbers:
        numbered = [
            figure for figure in figures
            if _figure_number(figure["caption"] or "") in requested_numbers
        ]
        if not numbered:
            numbered = [
                figure for figure in figures
                if figure["index"] + 1 in requested_numbers
            ]
        selected = numbered
    elif requested_pages:
        selected = [
            figure for figure in figures if figure["page"] in requested_pages
        ]
    elif _wants_all(question, "figure"):
        selected = figures
    else:
        scored = [
            (
                len(question_terms.intersection(_terms(figure["caption"] or ""))),
                figure,
            )
            for figure in figures
        ]
        best_score = max((score for score, _figure in scored), default=0)
        selected = [
            figure for score, figure in scored if score == best_score
        ] if best_score else []
        if not selected and include_graph:
            selected = [
                figure for figure in figures
                if re.search(
                    r"\b(?:chart|graph|plot|histogram|heat[\s-]?map|"
                    r"scatter[\s-]?plot|box[\s-]?plot|forest plot|"
                    r"volcano plot|roc curve|confusion matrix)\b",
                    figure["caption"] or "",
                    re.I,
                )
            ]
        if not selected:
            selected = [
                figure for figure in figures
                if (figure["paper_id"], figure["page"]) in relevant_pages
            ]
        if not selected and len(figures) == 1:
            selected = figures

    return selected[:limit], len(selected)


def select_tables(
    paper_ids: Iterable[str],
    papers: Dict[str, dict],
    question: str,
    relevant_pages: Set[Tuple[str, int]],
    limit: int = 12,
) -> Tuple[List[dict], int]:
    tables = []
    for paper_id in paper_ids:
        paper = papers.get(paper_id)
        if not paper:
            continue
        for position, table in enumerate(paper.get("tables", [])):
            if not isinstance(table, dict):
                continue
            raw_index = table.get("index", position)
            index = raw_index if isinstance(raw_index, int) else position
            page = table.get("page")
            if not isinstance(page, int) or page < 1:
                continue
            tables.append({
                **table,
                "paper_id": paper_id,
                "title": paper["title"],
                "index": index,
                "page": page,
            })

    if not tables:
        return [], 0

    requested_numbers = _requested_numbers(question, "table")
    requested_pages = _requested_pages(question)
    if requested_numbers:
        selected = [
            table for table in tables
            if table["index"] + 1 in requested_numbers
        ]
    elif requested_pages:
        selected = [table for table in tables if table["page"] in requested_pages]
    elif _wants_all(question, "table"):
        selected = tables
    else:
        selected = [
            table for table in tables
            if (table["paper_id"], table["page"]) in relevant_pages
        ]
        if not selected:
            question_terms = _terms(question)
            scored = [
                (
                    len(question_terms.intersection(_terms(" ".join(
                        str(cell)
                        for row in table.get("rows", [])
                        if isinstance(row, (list, tuple))
                        for cell in row
                    )))),
                    table,
                )
                for table in tables
            ]
            best_score = max((score for score, _table in scored), default=0)
            if best_score:
                selected = [table for score, table in scored if score == best_score]
        if not selected and len(tables) == 1:
            selected = tables

    return selected[:limit], len(selected)
