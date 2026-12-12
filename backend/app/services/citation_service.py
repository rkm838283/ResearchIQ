from typing import Dict, List


def format_citations(citations: List[dict], papers: Dict[str, dict]) -> str:
    return "\n".join(
        f"{index}. {citation['title']}, p. {citation['page']}"
        for index, citation in enumerate(citations, start=1)
    )
