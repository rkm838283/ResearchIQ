import app.backup as backup
import pytest

from app.services.file_storage import file_storage
from app.services.storage import ResearchRepository


def test_backup_and_restore_preserve_papers_and_files(monkeypatch, tmp_path):
    source_data = tmp_path / "source"
    source_repository = ResearchRepository(source_data / "index.sqlite3")
    monkeypatch.setattr(backup, "repository", source_repository)
    monkeypatch.setattr(file_storage, "repository", source_repository)

    pdf_key = file_storage.paper_key("paper-1", "user-1")
    figure_key = file_storage.figure_key("paper-1", "user-1", "figure.png")
    pdf_source = tmp_path / "paper.pdf"
    figure_source = tmp_path / "figure.png"
    pdf_source.write_bytes(b"pdf bytes")
    figure_source.write_bytes(b"png bytes")
    file_storage.upload_file(pdf_source, pdf_key)
    file_storage.upload_file(figure_source, figure_key)
    paper = {
        "id": "paper-1",
        "owner_id": "user-1",
        "title": "Backup test",
        "pdf_storage_key": pdf_key,
        "figures": [{"filename": "figure.png", "storage_key": figure_key}],
    }
    chunks = [{"text": "stored evidence", "page": 1}]
    source_repository.save_paper(paper, chunks)
    archive_path = tmp_path / "researchiq-backup.zip"

    assert backup.create_backup(archive_path) == 1

    restored_data = tmp_path / "restored"
    restored_repository = ResearchRepository(restored_data / "index.sqlite3")
    monkeypatch.setattr(backup, "repository", restored_repository)
    monkeypatch.setattr(file_storage, "repository", restored_repository)

    assert backup.restore_backup(archive_path) == 1
    assert restored_repository.load_papers() == [(paper, chunks)]
    assert file_storage.read_bytes(pdf_key) == b"pdf bytes"
    assert file_storage.read_bytes(figure_key) == b"png bytes"


def test_restore_refuses_to_overwrite_existing_records_without_opt_in(monkeypatch, tmp_path):
    data_dir = tmp_path / "data"
    repository = ResearchRepository(data_dir / "index.sqlite3")
    monkeypatch.setattr(backup, "repository", repository)
    monkeypatch.setattr(file_storage, "repository", repository)
    source = tmp_path / "source.pdf"
    source.write_bytes(b"pdf bytes")
    pdf_key = file_storage.paper_key("paper-1", "local")
    file_storage.upload_file(source, pdf_key)
    paper = {"id": "paper-1", "owner_id": "local", "pdf_storage_key": pdf_key, "figures": []}
    repository.save_paper(paper, [])
    archive = tmp_path / "backup.zip"
    backup.create_backup(archive)

    with pytest.raises(ValueError, match="already exist"):
        backup.restore_backup(archive)
