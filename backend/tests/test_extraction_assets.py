from app.services import image_analyzer, table_extractor


class FakeDocument:
    def __init__(self, pages):
        self.pages = pages

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def __iter__(self):
        return iter(self.pages)


def test_extracts_embedded_images(monkeypatch, tmp_path):
    class Page:
        def get_text(self, _kind):
            return "Figure 1: Study overview"

        def get_images(self, full):
            assert full is True
            return [(12,)]

    document = FakeDocument([Page()])
    document.extract_image = lambda _xref: {
        "width": 200,
        "height": 120,
        "ext": "png",
        "image": b"png-data",
    }
    monkeypatch.setattr(image_analyzer.fitz, "open", lambda _path: document)

    figures, warnings = image_analyzer.extract_figures(
        tmp_path / "paper.pdf", "paper-id", tmp_path / "figures"
    )

    assert len(figures) == 1
    assert figures[0]["caption"] == "Figure 1: Study overview"
    assert (tmp_path / "figures" / "paper-id" / figures[0]["filename"]).read_bytes() == b"png-data"
    assert warnings == []


def test_extracts_table_rows(monkeypatch, tmp_path):
    class Table:
        def extract(self):
            return [["Method", "Score"], ["A", "0.9"]]

    class Page:
        def get_text(self, _kind):
            return "This page contains enough selectable text to avoid table OCR."

        def find_tables(self):
            return type("Finder", (), {"tables": [Table()]})()

    monkeypatch.setattr(table_extractor.fitz, "open", lambda _path: FakeDocument([Page()]))

    tables, warnings = table_extractor.extract_tables(tmp_path / "paper.pdf")

    assert tables == [{
        "index": 0,
        "page": 1,
        "rows": [["Method", "Score"], ["A", "0.9"]],
    }]
    assert warnings == []


def test_text_rich_pages_skip_table_ocr(monkeypatch, tmp_path):
    class Page:
        def get_text(self, _kind):
            return "This page has selectable text and an embedded image."

        def find_tables(self, **_kwargs):
            return type("Finder", (), {"tables": []})()

        def get_images(self, full):
            assert full is True
            return [(1,)]

    def unexpected_ocr(_page):
        raise AssertionError("OCR should not run on a text-rich page")

    monkeypatch.setattr(
        table_extractor.fitz,
        "open",
        lambda _path: FakeDocument([Page()]),
    )
    monkeypatch.setattr("app.services.ocr_service.ocr_available", lambda: True)
    monkeypatch.setattr(table_extractor, "_extract_ocr_table", unexpected_ocr)

    tables, warnings = table_extractor.extract_tables(tmp_path / "paper.pdf")

    assert tables == []
    assert warnings == []
