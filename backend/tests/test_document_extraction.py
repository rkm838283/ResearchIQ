import fitz

from app.services.image_analyzer import extract_figures
from app.services.table_extractor import _ocr_table_rows


def test_extracts_vector_drawn_figure_regions(tmp_path):
    pdf_path = tmp_path / "vector-figure.pdf"
    document = fitz.open()
    page = document.new_page()
    page.draw_rect(fitz.Rect(100, 180, 400, 440), color=(0, 0, 1), width=3)
    page.draw_line((130, 400), (370, 220), color=(1, 0, 0), width=3)
    page.insert_text((100, 470), "Figure 1. Example vector figure")
    document.save(pdf_path)
    document.close()

    figures, warnings = extract_figures(pdf_path, "paper-test", tmp_path / "figures")

    assert not warnings
    assert len(figures) == 1
    assert figures[0]["source"] == "vector"
    assert (tmp_path / "figures" / "paper-test" / figures[0]["filename"]).is_file()


def test_ocr_table_rows_require_repeated_aligned_columns():
    data = {
        "text": ["Group", "Mean", "Treatment", "12.5", "Control", "8.3"],
        "left": [10, 140, 10, 140, 10, 140],
        "top": [10, 10, 40, 40, 70, 70],
        "width": [45, 35, 75, 25, 50, 25],
        "height": [12, 12, 12, 12, 12, 12],
    }

    assert _ocr_table_rows(data) == [
        ["Group", "Mean"],
        ["Treatment", "12.5"],
        ["Control", "8.3"],
    ]


def test_ocr_table_rows_keep_small_two_row_tables():
    data = {
        "text": ["Group", "Count", "Treatment", "120"],
        "left": [10, 140, 10, 140],
        "top": [10, 10, 40, 40],
        "width": [45, 35, 75, 25],
        "height": [12, 12, 12, 12],
    }

    assert _ocr_table_rows(data) == [
        ["Group", "Count"],
        ["Treatment", "120"],
    ]
