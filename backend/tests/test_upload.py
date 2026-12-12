from fastapi.testclient import TestClient
from app.main import app
from app.routes import upload as upload_route
from app.routes import papers as papers_route
from app.services.auth import current_user_id
from app.services.file_storage import file_storage
from app.services.storage import ResearchRepository
from app.services.vector_store import VectorStore
import hashlib
from io import BytesIO
from PIL import Image
import fitz


client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "ok"


def test_reject_non_pdf(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, current_user_id, lambda: "local")
    response = client.post(
        "/api/upload",
        files={"file": ("notes.txt", b"not a pdf", "text/plain")},
    )
    assert response.status_code == 400


def test_upload_persists_paper_and_serves_extracted_figure(monkeypatch, tmp_path):
    monkeypatch.setitem(app.dependency_overrides, current_user_id, lambda: "local")
    repository = ResearchRepository(tmp_path / "vector_db" / "researchiq.sqlite3")
    store = VectorStore()
    in_memory_papers = {}

    monkeypatch.setattr(upload_route, "papers", in_memory_papers)
    monkeypatch.setattr(upload_route, "store", store)
    monkeypatch.setattr(upload_route, "repository", repository)
    monkeypatch.setattr(file_storage, "repository", repository)
    monkeypatch.setattr(upload_route, "_library_loaded", False)
    monkeypatch.setattr(upload_route, "_library_revision", None)
    original_load_library = upload_route.load_library
    load_library_calls = []

    def track_library_load(force=False):
        load_library_calls.append(force)
        original_load_library(force)

    monkeypatch.setattr(upload_route, "load_library", track_library_load)
    monkeypatch.setattr(papers_route, "papers", in_memory_papers)
    monkeypatch.setattr(papers_route, "store", store)
    monkeypatch.setattr(papers_route, "repository", repository)

    image = Image.new("RGB", (200, 120), "white")
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")
    document = fitz.open()
    page = document.new_page()
    page.insert_text(
        (40, 40),
        "This paper has enough selectable text that optical character recognition is not needed.",
    )
    page.insert_image(fitz.Rect(40, 70, 240, 190), stream=image_bytes.getvalue())
    pdf_bytes = document.tobytes()
    document.close()

    response = TestClient(app).post(
        "/api/upload",
        files={"file": ("paper.pdf", pdf_bytes, "application/pdf")},
    )

    assert response.status_code == 200, response.text
    assert load_library_calls == [False]
    paper = response.json()["paper"]
    assert len(paper["figures"]) == 1
    assert paper["content_hash"]
    assert repository.load_papers()[0][0]["id"] == paper["id"]
    assert repository.read_file(paper["pdf_storage_key"], "local") == pdf_bytes
    assert repository.read_file(paper["text_storage_key"], "local")
    assert repository.read_file(paper["figures"][0]["storage_key"], "local")
    assert not (tmp_path / "papers").exists()
    assert not (tmp_path / "figures").exists()
    assert not (tmp_path / "extracted_text").exists()
    image_response = TestClient(app).get(paper["figures"][0]["url"])
    assert image_response.status_code == 200
    assert Image.open(BytesIO(image_response.content)).size == image.size

    duplicate_response = TestClient(app).post(
        "/api/upload",
        files={"file": ("renamed-copy.pdf", pdf_bytes, "application/pdf")},
    )

    assert duplicate_response.status_code == 409
    assert "already been uploaded" in duplicate_response.json()["detail"]
    assert len(repository.load_papers()) == 1


def test_upload_duplicate_check_backfills_hash_for_legacy_paper(monkeypatch, tmp_path):
    repository = ResearchRepository(tmp_path / "vector_db" / "researchiq.sqlite3")
    monkeypatch.setattr(upload_route, "repository", repository)
    monkeypatch.setattr(upload_route, "papers", {})
    monkeypatch.setattr(file_storage, "repository", repository)

    pdf_bytes = b"%PDF-legacy-paper"
    source = tmp_path / "legacy.pdf"
    source.write_bytes(pdf_bytes)
    object_key = file_storage.paper_key("paper-old", "local")
    file_storage.upload_file(source, object_key)
    repository.save_paper(
        {
            "id": "paper-old",
            "owner_id": "local",
            "size_bytes": len(pdf_bytes),
            "pdf_storage_key": object_key,
            "title": "Legacy paper",
        },
        [],
    )

    duplicate = upload_route._find_duplicate_paper(
        hashlib.sha256(pdf_bytes).hexdigest(),
        "local",
        len(pdf_bytes),
    )

    assert duplicate["id"] == "paper-old"
    assert repository.find_paper_by_content_hash(
        hashlib.sha256(pdf_bytes).hexdigest(),
        "local",
    )["id"] == "paper-old"
