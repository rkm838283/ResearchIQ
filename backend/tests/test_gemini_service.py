from app.config import settings
from app.services.gemini_service import GeminiService


def test_missing_model_error_explains_configuration(monkeypatch):
    monkeypatch.setattr(settings, "gemini_model", "retired-model")

    error = GeminiService._provider_error(
        type("NotFound", (Exception,), {})("404 model does not exist")
    )

    assert "retired-model" in str(error)
    assert "GEMINI_MODEL" in str(error)
    assert "gemini-3.5-flash-lite" in str(error)


def test_provider_error_redacts_api_key(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "private-test-key")

    error = GeminiService._provider_error(Exception("failure private-test-key"))

    assert "private-test-key" not in str(error)
    assert "[redacted]" in str(error)


def test_fallback_diagram_uses_short_relevant_evidence():
    diagram = GeminiService._build_evidence_diagram([
        {"text": "Treatment improved outcomes."},
    ])

    assert diagram is not None
    assert diagram["nodes"][0]["label"] == "Treatment improved outcomes."


def test_generated_answer_rejects_unknown_citation_sources():
    context = [{"source_id": "S1", "paper_id": "paper-1", "page": 2}]

    try:
        GeminiService._validate_answer_citations("The result is positive [S2].", context)
    except RuntimeError as error:
        assert "not present in the retrieved evidence" in str(error)
    else:
        raise AssertionError("Unknown citations must be rejected")


def test_generated_answer_requires_citations_for_factual_claims():
    context = [{"source_id": "S1", "paper_id": "paper-1", "page": 2}]

    try:
        GeminiService._validate_answer_citations("The result is positive.", context)
    except RuntimeError as error:
        assert "without source citations" in str(error)
    else:
        raise AssertionError("Uncited factual answers must be rejected")
