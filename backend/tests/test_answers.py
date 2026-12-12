from app.config import settings
from app.services.gemini_service import GeminiService


def test_local_answer_returns_matching_evidence_with_source():
    context = [
        {
            "paper_id": "paper-1",
            "page": 4,
            "text": (
                "The experiment was a randomized controlled trial. "
                "The study enrolled 240 participants."
            ),
        },
        {
            "paper_id": "paper-1",
            "page": 9,
            "text": "The findings indicate a substantial improvement in outcomes.",
        },
    ]

    answer = GeminiService._extractive_answer(
        "What research method did the authors use?",
        context,
        {"paper-1": "Clinical Trial Paper"},
    )

    assert "randomized controlled trial" in answer
    assert "Clinical Trial Paper, p. 4" in answer
    assert "improvement in outcomes" not in answer


def test_local_answer_does_not_guess_when_evidence_is_missing():
    answer = GeminiService._extractive_answer(
        "Who won the World Cup in 2018?",
        [{
            "paper_id": "paper-1",
            "page": 1,
            "text": "The experiment measured treatment outcomes in adult patients.",
        }],
        {"paper-1": "Clinical Trial Paper"},
    )

    assert "not enough evidence" in answer
    assert "France" not in answer


def test_diagram_validator_rejects_edges_to_unknown_nodes():
    diagram = {
        "title": "Study",
        "nodes": [{"id": "n1", "label": "Participants"}],
        "edges": [{"from": "n1", "to": "missing"}],
    }

    assert GeminiService._validate_diagram(diagram) is None


def test_local_visual_response_includes_evidence_diagram(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    context = [{
        "paper_id": "paper-1",
        "page": 1,
        "text": "The study enrolled 120 participants. The treatment reduced recovery time.",
    }]

    response = GeminiService().answer_with_diagram(
        "What did the treatment do?", context, {"paper-1": "Study"}
    )

    assert response["diagram"]["title"] == "Evidence from selected papers"
    assert len(response["diagram"]["nodes"]) == 2


def test_local_answer_does_not_create_diagram_unless_requested(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    context = [{
        "paper_id": "paper-1",
        "page": 1,
        "text": "The study enrolled 120 participants. The treatment reduced recovery time.",
    }]

    response = GeminiService().answer_with_diagram(
        "What did the treatment do?",
        context,
        {"paper-1": "Study"},
        include_diagram=False,
    )

    assert response["answer"]
    assert response["diagram"] is None
