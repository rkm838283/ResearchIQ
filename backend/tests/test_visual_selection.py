from app.services.visual_selection import (
    has_explicit_visual_location,
    select_figures,
    select_tables,
)


def test_selects_requested_figure_number_from_caption():
    papers = {
        "paper-1": {
            "title": "Trial",
            "figures": [
                {"index": 0, "page": 3, "caption": "Figure 1: Study design"},
                {"index": 1, "page": 8, "caption": "Figure 2: Treatment outcomes"},
            ],
        },
    }

    figures, count = select_figures(
        ["paper-1"],
        papers,
        "Show figure 2",
        {("paper-1", 3)},
        False,
    )

    assert count == 1
    assert figures[0]["page"] == 8
    assert figures[0]["url"] == "/api/papers/paper-1/figures/1"


def test_selects_chart_by_number_from_caption():
    papers = {
        "paper-1": {
            "title": "Trial",
            "figures": [
                {"index": 0, "page": 3, "caption": "Figure 1: Study design"},
                {"index": 1, "page": 8, "caption": "Chart 2: Response rate"},
            ],
        },
    }

    figures, count = select_figures(
        ["paper-1"],
        papers,
        "Show chart 2",
        set(),
        True,
    )

    assert count == 1
    assert figures[0]["page"] == 8


def test_selects_caption_match_before_unrelated_retrieved_page_figure():
    papers = {
        "paper-1": {
            "title": "Trial",
            "figures": [
                {"index": 0, "page": 3, "caption": "Figure 1: Study design"},
                {"index": 1, "page": 8, "caption": "Figure 2: Treatment outcomes"},
            ],
        },
    }

    figures, _count = select_figures(
        ["paper-1"],
        papers,
        "Show a figure about treatment outcomes",
        {("paper-1", 3)},
        False,
    )

    assert [figure["page"] for figure in figures] == [8]


def test_all_figure_request_is_capped_and_reports_total():
    papers = {
        "paper-1": {
            "title": "Trial",
            "figures": [
                {"index": index, "page": index + 1, "caption": f"Figure {index + 1}"}
                for index in range(15)
            ],
        },
    }

    figures, count = select_figures(
        ["paper-1"],
        papers,
        "Show all figures",
        set(),
        False,
    )

    assert len(figures) == 12
    assert count == 15


def test_selects_requested_table_number_even_when_retrieval_missed_its_page():
    papers = {
        "paper-1": {
            "title": "Trial",
            "tables": [
                {"index": 0, "page": 3, "rows": [["Group"], ["Control"]]},
                {"index": 1, "page": 8, "rows": [["Group"], ["Treatment"]]},
            ],
        },
    }

    tables, count = select_tables(
        ["paper-1"],
        papers,
        "Show table 2",
        {("paper-1", 3)},
    )

    assert count == 1
    assert tables[0]["page"] == 8


def test_explicit_visual_location_supports_table_number_and_page_abbreviations():
    assert has_explicit_visual_location("Graph the data from table 2")
    assert has_explicit_visual_location("Show the chart on p. 7")
    assert not has_explicit_visual_location("Graph the response results")
