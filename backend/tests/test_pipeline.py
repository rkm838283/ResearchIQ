from app.services.rag_pipeline import build_citations


def test_build_citations_deduplicates_pages():
    results = [
        {"paper_id": "a", "page": 3, "text": "one"},
        {"paper_id": "a", "page": 3, "text": "two"},
    ]
    citations = build_citations(results, {"a": {"title": "Paper A"}})
    assert len(citations) == 1
    assert citations[0]["title"] == "Paper A"
    assert citations[0]["source_id"] == "S1"
