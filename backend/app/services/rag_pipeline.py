from typing import Dict, List


def build_citations(results: List[dict], papers: Dict[str, dict]) -> List[dict]:
    citations = []
    seen = set()
    for item in results:
        key = (item["paper_id"], item["page"])
        if key in seen:
            continue
        seen.add(key)
        paper = papers.get(item["paper_id"])
        citations.append({
            "source_id": f"S{len(citations) + 1}",
            "paper_id": item["paper_id"],
            "title": paper["title"] if paper else item["paper_id"],
            **{k: (paper or {}).get(k) for k in ("authors", "year", "journal", "publisher", "doi", "url")},
            "page": item["page"],
            "excerpt": " ".join(item["text"].split())[:500],
        })
    return citations
