from app.services.chart_builder import build_chart


def test_builds_bar_chart_data_from_numeric_table_cells():
    chart = build_chart([{
        "title": "Trial Study",
        "page": 5,
        "rows": [
            ["Group", "Response rate"],
            ["Treatment", "82%"],
            ["Control", "67%"],
        ],
    }])

    assert chart == {
        "title": "Trial Study · Response rate · Page 5",
        "labels": ["Treatment", "Control"],
        "values": [82.0, 67.0],
        "type": "bar",
        "paper_id": None,
        "page": 5,
    }


def test_skips_tables_without_enough_numeric_rows():
    assert build_chart([{
        "rows": [["Method", "Description"], ["A", "Randomized"]],
    }]) is None


def test_selects_numeric_column_that_matches_question():
    chart = build_chart([{
        "title": "Trial Study",
        "page": 5,
        "rows": [
            ["Group", "Sample size", "Response rate"],
            ["Treatment", "100", "82%"],
            ["Control", "100", "67%"],
        ],
    }], "Make a chart of response rate")

    assert chart["title"] == "Trial Study · Response rate · Page 5"
    assert chart["values"] == [82.0, 67.0]


def test_parses_leading_decimal_and_scientific_notation():
    chart = build_chart([{
        "title": "Dose response",
        "page": 3,
        "rows": [
            ["Dose", "p value"],
            ["Low", ".05"],
            ["High", "1.2e-3"],
        ],
    }])

    assert chart["values"] == [0.05, 0.0012]


def test_chooses_relevant_table_and_numeric_measurement_column():
    chart = build_chart([
        {
            "title": "Trial Study",
            "page": 2,
            "rows": [
                ["Group", "Sample count"],
                ["Treatment", "100"],
                ["Control", "95"],
            ],
        },
        {
            "title": "Trial Study",
            "page": 8,
            "rows": [
                ["Group", "Response rate"],
                ["Treatment", "82%"],
                ["Control", "67%"],
            ],
        },
    ], "Graph the response rate")

    assert chart["page"] == 8
    assert chart["values"] == [82.0, 67.0]


def test_avoids_picking_unrelated_chart_when_multiple_tables_exist():
    tables = [
        {
            "title": "Trial Study",
            "page": page,
            "rows": [
                ["Group", "Metric"],
                ["Treatment", str(80 + page)],
                ["Control", str(60 + page)],
            ],
        }
        for page in (2, 8)
    ]

    assert build_chart(tables, "Graph the limitations") is None


def test_avoids_arbitrary_chart_when_generic_request_matches_multiple_tables():
    tables = [
        {
            "title": "Trial Study",
            "page": page,
            "rows": [
                ["Group", "Metric"],
                ["Treatment", "80"],
                ["Control", "60"],
            ],
        }
        for page in (2, 8)
    ]

    assert build_chart(tables, "Generate a graph") is None


def test_skips_malformed_table_rows_instead_of_crashing():
    assert build_chart([{
        "rows": [None, "not a row", ["Treatment", "82"]],
    }]) is None
    assert build_chart([None, {"rows": None}]) is None


def test_preserves_requested_line_chart_type():
    chart = build_chart([{
        "page": 2,
        "rows": [
            ["Week", "Response"],
            ["Week 1", "4"],
            ["Week 2", "7"],
        ],
    }], "Draw a line graph of response")

    assert chart["type"] == "line"


def test_does_not_misrepresent_specialized_plot_as_a_bar_chart():
    table = [{
        "rows": [
            ["Group", "Value"],
            ["Treatment", "8"],
            ["Control", "4"],
        ],
    }]

    assert build_chart(table, "Make a scatter plot") is None
