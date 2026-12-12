from app.config import settings
from app.services.file_storage import file_storage
from app.services.storage import ResearchRepository
from app import migrate_files_to_database as migration


def test_local_files_are_verified_before_metadata_update_and_optional_cleanup(
    monkeypatch,
    tmp_path,
):
    data_dir = tmp_path / "data"
    repository = ResearchRepository(tmp_path / "database.sqlite3")
    monkeypatch.setattr(migration, "DATA_DIR", data_dir)
    monkeypatch.setattr(migration, "repository", repository)
    monkeypatch.setattr(file_storage, "repository", repository)
    monkeypatch.setattr(settings, "storage_backend", "database")
    monkeypatch.setattr(settings, "database_url", "postgresql://configured")

    paper_id = "paper-1"
    owner_id = "user-1"
    pdf_path = data_dir / "papers" / f"{paper_id}.pdf"
    text_path = data_dir / "extracted_text" / f"{paper_id}.txt"
    figure_path = data_dir / "figures" / paper_id / "figure.png"
    unrelated_path = data_dir / "unrelated.pdf"
    for path in (pdf_path, text_path, figure_path, unrelated_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(b"pdf data")
    text_path.write_text("extracted text", encoding="utf-8")
    figure_path.write_bytes(b"figure data")
    unrelated_path.write_bytes(b"leave this alone")
    paper = {
        "id": paper_id,
        "owner_id": owner_id,
        "figures": [{"filename": "figure.png"}],
    }
    repository.save_paper(paper, [{"text": "chunk", "page": 1}])

    assert migration.migrate_files(delete_local=True) == 1

    stored_paper, _chunks = repository.load_papers(owner_id)[0]
    assert stored_paper["pdf_storage_key"] == file_storage.paper_key(
        paper_id,
        owner_id,
    )
    assert stored_paper["text_storage_key"] == file_storage.text_key(
        paper_id,
        owner_id,
    )
    assert stored_paper["figures"][0]["storage_key"] == file_storage.figure_key(
        paper_id,
        owner_id,
        "figure.png",
    )
    assert file_storage.read_bytes(stored_paper["pdf_storage_key"]) == b"pdf data"
    assert file_storage.read_bytes(stored_paper["text_storage_key"]) == b"extracted text"
    assert file_storage.read_bytes(
        stored_paper["figures"][0]["storage_key"]
    ) == b"figure data"
    assert not pdf_path.exists()
    assert not text_path.exists()
    assert not figure_path.exists()
    assert unrelated_path.read_bytes() == b"leave this alone"
