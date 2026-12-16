import fitz
from fastapi.testclient import TestClient

from app.main import app
from app.routes import papers, upload
from app.services.bibliography import publication, references
from app.services.file_storage import file_storage
from app.services.storage import ResearchRepository
from app.services.vector_store import VectorStore


def test_publication_end_to_end(tmp_path, monkeypatch):
    db = ResearchRepository(tmp_path / "papers.db")
    library = {}
    for module in (upload, papers):
        monkeypatch.setattr(module, "papers", library)
        monkeypatch.setattr(module, "repository", db)
    monkeypatch.setattr(upload, "store", VectorStore())
    monkeypatch.setattr(upload, "_library_loaded", False)
    monkeypatch.setattr(upload, "_library_revision", None)
    monkeypatch.setattr(file_storage, "repository", db)
    with fitz.open() as document:
        document.set_xml_metadata('<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
            'xmlns:prism="http://prismstandard.org/namespaces/basic/2.0/">'
            '<rdf:Description prism:volume="7"><prism:number>2</prism:number></rdf:Description></rdf:RDF>')
        document.new_page().insert_text((50, 60), "Tracking Leaf Growth\nAuthors: Ada Lee; Sam Singh\n"
            "Journal: Plant Studies\nPublisher: Example Press\nPublished: 2024\nDOI: 10.1234/test.1")
        document.new_page().insert_text((50, 60), "References\n[1] Smith, A. 2020. Growth.\n"
            "doi:10.9876/leaf.\n[2] Chen, B. 2021. Other plants.")
        pdf = document.tobytes()
    client = TestClient(app)
    paper = client.post("/api/upload", files={"file": ("paper1.pdf", pdf, "application/pdf")}).json()["paper"]
    path = "/api/papers/" + paper["id"]
    assert client.get(path + "/pdf").content == pdf
    data = client.get(path + "/bibliography").json()
    assert data["title"] == "Tracking Leaf Growth"
    assert data["journal"] == "Plant Studies" and data["publisher"] == "Example Press"
    assert data["url"] == "https://doi.org/10.1234/test.1"
    assert "Lee, A., & Singh, S. (2024)" in data["apa"]
    assert "A. Lee and S. Singh" in data["ieee"]
    assert "year = {2024}" in data["bibtex"]
    assert "Plant Studies, 7(2)" in data["apa"]
    assert len(data["references"]) == 2
    assert data["references"][0]["doi"] == "10.9876/leaf"
    assert data["references"][0]["page"] == 2
    library[paper["id"]]["owner_id"] = "other"
    for endpoint in ("/pdf", "/bibliography"):
        assert client.get(path + endpoint).status_code == 404


def test_no_borrowed_metadata():
    info = publication("paper", [], "original.pdf", "Abstract\nReferences\n[1] 10.1234/example")
    assert info["title"] == "original" and not info["doi"] and info["year"] is None
    assert not publication("Title", [], "a.pdf", "URL: javascript:alert(1)")["url"]
    assert references([{"page": 1, "text": "We discuss references in this paragraph."}]) == []
