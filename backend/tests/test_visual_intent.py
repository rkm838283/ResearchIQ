from app.services.visual_intent import (
    requests_excerpts,
    requests_diagram,
    requests_graph,
    requests_tables,
    requests_visual,
)


def test_normal_question_does_not_request_visuals():
    assert not requests_visual("What did the study find?")


def test_explicit_visual_question_requests_visuals():
    assert requests_visual("Show me a diagram of the research method.")
    assert requests_visual("Which figure shows the trial results?")
    assert requests_visual("Show me Fig. 2 from the results.")
    assert requests_visual("Can you display the workflow infographic?")
    assert requests_visual("Show the confusion matrix and heat map.")
    assert not requests_diagram("Show the heat map from the paper.")
    assert requests_diagram("Draw a diagram of the experiment.")


def test_explicit_table_or_excerpt_request_is_detected():
    assert requests_tables("Show me the table with the participant counts.")
    assert requests_excerpts("Quote the exact passage describing the participants.")
    assert not requests_tables("How many participants were in the trial?")
    assert not requests_excerpts("How many participants were in the trial?")


def test_graph_requests_are_detected_without_making_normal_questions_visual():
    assert requests_graph("Generate a graph of the treatment results.")
    assert requests_graph("Plot the response values.")
    assert requests_graph("Show the ROC curve and confusion matrix.")
    assert not requests_graph("What were the treatment results?")
