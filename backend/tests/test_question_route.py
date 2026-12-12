from app.config import settings
from app.models.schemas import QuestionRequest
from app.routes import question as question_route
from app.services.vector_store import VectorStore


def test_question_route_returns_ranked_grounded_evidence(monkeypatch):
    paper = {
        "id": "paper-1",
        "title": "Trial Study",
        "figures": [
            {"page": 4, "caption": "Trial design", "url": "/api/papers/paper-1/figures/0"},
            {"page": 9, "caption": "Results chart", "url": "/api/papers/paper-1/figures/1"},
        ],
        "tables": [
            {"index": 0, "page": 4, "rows": [["Group", "Count"], ["Treatment", "120"]]},
        ],
    }
    store = VectorStore()
    store.add("paper-1", [
        {
            "text": (
                "The experiment was a randomized controlled trial. "
                "We assigned 240 participants to treatment and control groups."
            ),
            "page": 4,
        },
        {
            "text": "The findings indicate a substantial improvement in outcomes.",
            "page": 9,
        },
    ])
    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(question_route, "store", store)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    response = question_route.ask_question(
        QuestionRequest(paper_ids=["paper-1"], question="What research method was used?"),
        owner_id="local",
    )

    assert response["mode"] == "extractive"
    assert "randomized controlled trial" in response["answer"]
    assert "[Trial Study, p. 4]" in response["answer"]
    assert response["citations"][0]["page"] == 4
    assert response["citations"][0]["source_id"] == "S1"
    assert "excerpt" not in response["citations"][0]
    assert response["figures"] == []
    assert response["tables"] == []
    assert response["diagram"] is None


def test_visual_question_returns_diagram_and_matching_figures(monkeypatch):
    paper = {
        "id": "paper-1",
        "title": "Trial Study",
        "figures": [
            {"page": 4, "caption": "Trial design", "url": "/api/papers/paper-1/figures/0"},
            {"page": 9, "caption": "Results chart", "url": "/api/papers/paper-1/figures/1"},
        ],
    }
    store = VectorStore()
    store.add("paper-1", [
        {
            "text": (
                "The experiment was a randomized controlled trial. "
                "We assigned 240 participants to treatment and control groups."
            ),
            "page": 4,
        },
        {
            "text": "The findings indicate a substantial improvement in outcomes.",
            "page": 9,
        },
    ])
    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(question_route, "store", store)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    response = question_route.ask_question(
        QuestionRequest(
            paper_ids=["paper-1"],
            question="Show me a diagram of the research method.",
        ),
        owner_id="local",
    )

    assert response["diagram"]["nodes"]
    assert [figure["page"] for figure in response["figures"]] == [4]


def test_graph_question_generates_chart_from_matching_table(monkeypatch):
    paper = {
        "id": "paper-1",
        "title": "Trial Study",
        "tables": [{
            "index": 0,
            "page": 4,
            "rows": [
                ["Group", "Outcome"],
                ["Treatment", "82"],
                ["Control", "67"],
            ],
        }],
    }
    results = [{
        "paper_id": "paper-1",
        "text": "The treatment group had better outcomes than the control group.",
        "page": 4,
    }]
    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(question_route, "retrieve", lambda *_args, **_kwargs: results)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    response = question_route.ask_question(
        QuestionRequest(
            paper_ids=["paper-1"],
            question="Generate a graph of the outcomes.",
        ),
        owner_id="local",
    )

    assert response["chart"]["labels"] == ["Treatment", "Control"]
    assert response["chart"]["values"] == [82.0, 67.0]
    assert response["tables"] == []
    assert response["diagram"] is None


def test_graph_question_finds_numeric_table_outside_retrieved_pages(monkeypatch):
    paper = {
        "id": "paper-1",
        "title": "Trial Study",
        "tables": [{
            "index": 0,
            "page": 9,
            "rows": [
                ["Group", "Outcome"],
                ["Treatment", "82"],
                ["Control", "67"],
            ],
        }],
    }
    results = [{
        "paper_id": "paper-1",
        "text": "The treatment group had better outcomes than the control group.",
        "page": 4,
    }]
    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(question_route, "retrieve", lambda *_args, **_kwargs: results)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    response = question_route.ask_question(
        QuestionRequest(
            paper_ids=["paper-1"],
            question="Generate a graph of the outcomes.",
        ),
        owner_id="local",
    )

    assert response["chart"]["title"] == "Trial Study · Outcome · Page 9"
    assert response["chart"]["values"] == [82.0, 67.0]
    assert response["diagram"] is None
    assert {citation["page"] for citation in response["citations"]} == {4, 9}


def test_specific_table_chart_request_does_not_fall_back_to_another_table(monkeypatch):
    paper = {
        "id": "paper-1",
        "title": "Trial Study",
        "tables": [
            {
                "index": 0,
                "page": 3,
                "rows": [
                    ["Group", "Outcome"],
                    ["Treatment", "82"],
                    ["Control", "67"],
                ],
            },
            {
                "index": 1,
                "page": 8,
                "rows": [
                    ["Method", "Description"],
                    ["A", "Randomized"],
                    ["B", "Observational"],
                ],
            },
        ],
    }
    results = [{
        "paper_id": "paper-1",
        "text": "The treatment group had better outcomes than the control group.",
        "page": 3,
    }]
    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(question_route, "retrieve", lambda *_args, **_kwargs: results)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    response = question_route.ask_question(
        QuestionRequest(
            paper_ids=["paper-1"],
            question="Generate a graph from table 2.",
        ),
        owner_id="local",
    )

    assert response["chart"] is None
    assert [table["index"] for table in response["tables"]] == [1]
    assert "numeric tables" in response["visual_notice"]


def test_graph_request_shows_only_figure_when_no_numeric_table_exists(monkeypatch):
    paper = {
        "id": "paper-1",
        "title": "Trial Study",
        "figures": [{
            "page": 9,
            "caption": "Study outcome plot",
            "url": "/api/papers/paper-1/figures/0",
        }],
    }
    results = [{
        "paper_id": "paper-1",
        "text": "The treatment group had better outcomes than the control group.",
        "page": 4,
    }]
    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(question_route, "retrieve", lambda *_args, **_kwargs: results)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    response = question_route.ask_question(
        QuestionRequest(
            paper_ids=["paper-1"],
            question="Generate a graph of the outcomes.",
        ),
        owner_id="local",
    )

    assert response["chart"] is None
    assert response["diagram"] is None
    assert response["figures"][0]["page"] == 9
    assert "numeric tables" in response["visual_notice"]


def test_graph_request_matches_figure_caption_when_page_is_not_retrieved(monkeypatch):
    paper = {
        "id": "paper-1",
        "title": "Trial Study",
        "figures": [
            {
                "page": 8,
                "caption": "Study method",
                "url": "/api/papers/paper-1/figures/0",
            },
            {
                "page": 9,
                "caption": "Treatment outcomes plot",
                "url": "/api/papers/paper-1/figures/1",
            },
        ],
    }
    results = [{
        "paper_id": "paper-1",
        "text": "The treatment group had better outcomes than the control group.",
        "page": 4,
    }]
    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(question_route, "retrieve", lambda *_args, **_kwargs: results)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    response = question_route.ask_question(
        QuestionRequest(
            paper_ids=["paper-1"],
            question="Generate a graph of treatment outcomes.",
        ),
        owner_id="local",
    )

    assert [figure["page"] for figure in response["figures"]] == [9]


def test_visual_question_explains_when_no_evidence_is_available(monkeypatch):
    monkeypatch.setattr(question_route, "papers", {
        "paper-1": {"id": "paper-1", "title": "Trial Study"},
    })
    monkeypatch.setattr(question_route, "retrieve", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(settings, "gemini_api_key", "")

    response = question_route.ask_question(
        QuestionRequest(
            paper_ids=["paper-1"],
            question="Generate an image of the study results.",
        ),
        owner_id="local",
    )

    assert response["diagram"] is None
    assert response["figures"] == []
    assert "couldn’t find matching paper passages" in response["visual_notice"]


def test_gemini_receives_visual_request_only_when_question_asks(monkeypatch):
    paper = {"id": "paper-1", "title": "Trial Study"}
    results = [{
        "paper_id": "paper-1",
        "text": "The study enrolled 120 participants in a randomized trial.",
        "page": 2,
    }]
    calls = []

    def answer_with_diagram(_question, _context, _titles, include_diagram):
        calls.append(include_diagram)
        return {"answer": "The study enrolled 120 participants. [S1]", "diagram": None}

    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(
        question_route,
        "retrieve",
        lambda *_args, **_kwargs: results,
    )
    monkeypatch.setattr(question_route.gemini, "answer_with_diagram", answer_with_diagram)
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")

    question_route.ask_question(
        QuestionRequest(paper_ids=["paper-1"], question="How many participants?"),
        owner_id="local",
    )
    question_route.ask_question(
        QuestionRequest(paper_ids=["paper-1"], question="Generate a graph of the results."),
        owner_id="local",
    )
    question_route.ask_question(
        QuestionRequest(paper_ids=["paper-1"], question="Show figure 2."),
        owner_id="local",
    )
    question_route.ask_question(
        QuestionRequest(paper_ids=["paper-1"], question="Draw a diagram of the study."),
        owner_id="local",
    )

    assert calls == [False, False, False, True]


def test_tables_and_excerpts_are_returned_only_when_explicitly_requested(monkeypatch):
    paper = {
        "id": "paper-1",
        "title": "Trial Study",
        "tables": [{
            "index": 0,
            "page": 2,
            "rows": [["Group", "Count"], ["Treatment", "120"]],
        }],
    }
    results = [{
        "paper_id": "paper-1",
        "text": "The treatment group included 120 participants.",
        "page": 2,
    }]
    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(question_route, "retrieve", lambda *_args, **_kwargs: results)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    ordinary = question_route.ask_question(
        QuestionRequest(paper_ids=["paper-1"], question="How many participants were treated?"),
        owner_id="local",
    )
    requested = question_route.ask_question(
        QuestionRequest(
            paper_ids=["paper-1"],
            question="Show me the table and quote the exact passage.",
        ),
        owner_id="local",
    )

    assert ordinary["tables"] == []
    assert "excerpt" not in ordinary["citations"][0]
    assert requested["tables"][0]["rows"] == paper["tables"][0]["rows"]
    assert requested["tables"][0]["title"] == "Trial Study"
    assert "excerpt" in requested["citations"][0]


def test_question_route_states_when_no_passage_matches(monkeypatch):
    paper = {"id": "paper-1", "title": "Trial Study"}
    store = VectorStore()
    store.add("paper-1", [
        {"text": "The experiment measured treatment outcomes in adult patients.", "page": 1}
    ])
    monkeypatch.setattr(question_route, "papers", {"paper-1": paper})
    monkeypatch.setattr(question_route, "store", store)
    monkeypatch.setattr(settings, "gemini_api_key", "")

    response = question_route.ask_question(
        QuestionRequest(paper_ids=["paper-1"], question="Who won the World Cup in 2018?"),
        owner_id="local",
    )

    assert "couldn’t find relevant passages" in response["answer"]
    assert response["citations"] == []
