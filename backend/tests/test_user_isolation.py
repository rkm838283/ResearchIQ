from fastapi.testclient import TestClient

from app.main import app
from app.services.auth import current_user_id
from app.routes import comparison, papers as papers_route, question, upload


def test_paper_library_only_returns_signed_in_users_papers(monkeypatch):
    user_papers = {
        "paper-a": {"id": "paper-a", "owner_id": "user-a", "title": "Private A"},
        "paper-b": {"id": "paper-b", "owner_id": "user-b", "title": "Private B"},
    }
    app.dependency_overrides[current_user_id] = lambda: "user-a"
    app.dependency_overrides[upload.library_dependency] = lambda: None
    try:
        with TestClient(app) as client:
            monkeypatch.setattr(upload, "papers", user_papers)
            monkeypatch.setattr(papers_route, "papers", user_papers)
            monkeypatch.setattr(question, "papers", user_papers)
            monkeypatch.setattr(comparison, "papers", user_papers)
            response = client.get("/api/papers")
            private_paper = client.get("/api/papers/paper-b")
            private_figure = client.get("/api/papers/paper-b/figures/0")
            private_delete = client.delete("/api/papers/paper-b")
            private_question = client.post(
                "/api/question",
                json={"paper_ids": ["paper-b"], "question": "What is this study about?"},
            )
            private_comparison = client.post(
                "/api/compare",
                json={"paper_ids": ["paper-a", "paper-b"]},
            )
    finally:
        app.dependency_overrides.pop(current_user_id, None)
        app.dependency_overrides.pop(upload.library_dependency, None)

    assert response.status_code == 200
    assert [paper["id"] for paper in response.json()["papers"]] == ["paper-a"]
    assert private_paper.status_code == 404
    assert private_figure.status_code == 404
    assert private_delete.status_code == 404
    assert private_question.status_code == 404
    assert private_comparison.status_code == 404
