import numpy as np

from app.config import settings
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore


def test_vector_search():
    store = VectorStore()
    store.add("paper-1", [{"text": "machine learning experiments", "page": 2}])
    results = store.search("machine learning", ["paper-1"], top_k=1)
    assert len(results) == 1
    assert results[0]["page"] == 2


def test_search_ranks_methodology_passage_for_method_question():
    store = VectorStore()
    store.add("paper-1", [
        {
            "text": (
                "The experiment was a randomized controlled trial. "
                "We assigned 240 participants to the treatment and control groups."
            ),
            "page": 4,
        },
        {
            "text": (
                "The findings indicate a substantial improvement in the primary "
                "outcome measure at the final assessment."
            ),
            "page": 9,
        },
    ])

    results = store.search("What research method did the authors use?", ["paper-1"])

    assert results
    assert results[0]["page"] == 4
    assert "trial" in results[0]["matched_terms"]


def test_search_does_not_return_unrelated_text():
    store = VectorStore()
    store.add("paper-1", [
        {"text": "The experiment measured treatment outcomes in adult patients.", "page": 1}
    ])

    assert store.search("Who won the World Cup in 2018?", ["paper-1"]) == []


def test_semantic_search_finds_paraphrase_without_shared_keywords(monkeypatch):
    store = VectorStore()
    relevant = np.zeros(store.embeddings.dimensions, dtype=np.float32)
    relevant[1] = 1
    unrelated = np.zeros(store.embeddings.dimensions, dtype=np.float32)
    unrelated[0] = 1

    def fake_embed_many(texts, task_type="RETRIEVAL_DOCUMENT"):
        return np.vstack([
            relevant if "randomized" in text else unrelated
            for text in texts
        ])

    monkeypatch.setattr(store.embeddings, "embed_many", fake_embed_many)
    monkeypatch.setattr(store.embeddings, "embed", lambda _text, task_type: relevant)
    store.add("paper-1", [
        {"text": "A randomized controlled trial enrolled participants.", "page": 2},
        {"text": "Astronomical observations measured distant galaxies.", "page": 8},
    ])

    results = store.search("How was the experiment designed?", ["paper-1"])

    assert results[0]["page"] == 2
    assert results[0]["semantic_score"] == 1.0
    assert results[0]["matched_terms"] == []


def test_search_is_scoped_to_owner():
    store = VectorStore()
    store.add(
        "paper-1",
        [{"text": "randomized trial participants", "page": 1}],
        owner_id="user-a",
    )
    store.add(
        "paper-2",
        [{"text": "randomized trial participants", "page": 2}],
        owner_id="user-b",
    )

    results = store.search("randomized trial", [], owner_id="user-a")

    assert [result["paper_id"] for result in results] == ["paper-1"]


def test_restored_stale_embeddings_use_lexical_retrieval_with_warning():
    store = VectorStore()
    store.restore(
        "paper-old",
        [{
            "text": "randomized trial participants",
            "page": 1,
            "embedding": [1.0] * settings.embedding_dimensions,
            "embedding_model": "retired-embedding-model",
        }],
        owner_id="user-a",
    )

    results = store.search("randomized trial", [], owner_id="user-a")

    assert results
    assert store.last_search_warning
    assert "reindexing" in store.last_search_warning


def test_embedding_is_normalized():
    vector = EmbeddingService().embed("retrieval augmented generation")
    assert abs(float(vector.dot(vector) - 1.0)) < 0.01


def test_local_embedding_provider_does_not_require_gemini(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "configured-test-key")
    monkeypatch.setattr(settings, "embedding_provider", "local")
    service = EmbeddingService()

    vector = service.embed("private paper text")

    assert service.model_name.startswith("local-hash-")
    assert abs(float(vector.dot(vector) - 1.0)) < 0.01
