import pytest

from app.services.file_storage import FileStorage
from app.services.storage import ResearchRepository


def test_database_file_storage_round_trips_bytes_and_deletes(tmp_path):
    repository = ResearchRepository(tmp_path / "research.sqlite3")
    storage = FileStorage(repository)
    source = tmp_path / "paper.pdf"
    source.write_bytes(b"pdf contents")
    key = storage.paper_key("paper-1", "user-1")

    storage.upload_file(source, key)

    assert storage.read_bytes(key) == b"pdf contents"
    assert repository.read_file(key, "user-1") == b"pdf contents"
    assert not (tmp_path / "papers").exists()

    storage.delete_many([key])

    with pytest.raises(FileNotFoundError):
        storage.read_bytes(key)


def test_database_file_storage_scopes_objects_to_the_key_owner(tmp_path):
    repository = ResearchRepository(tmp_path / "research.sqlite3")
    storage = FileStorage(repository)
    source = tmp_path / "figure.png"
    source.write_bytes(b"image contents")
    key = storage.figure_key("paper-1", "user-1", "figure.png")
    other_owner_key = storage.figure_key("paper-1", "user-2", "figure.png")
    storage.upload_file(source, key)

    with pytest.raises(FileNotFoundError):
        storage.read_bytes(other_owner_key)


@pytest.mark.parametrize(
    "key",
    ["", "../paper.pdf", "papers/../paper.pdf", "papers/user-1"],
)
def test_database_file_storage_rejects_invalid_keys(tmp_path, key):
    storage = FileStorage(ResearchRepository(tmp_path / "research.sqlite3"))

    with pytest.raises(ValueError):
        storage.read_bytes(key)


def test_paper_deletion_removes_associated_database_files(tmp_path):
    repository = ResearchRepository(tmp_path / "research.sqlite3")
    storage = FileStorage(repository)
    source = tmp_path / "paper.pdf"
    source.write_bytes(b"pdf contents")
    key = storage.paper_key("paper-1", "user-1")
    storage.upload_file(source, key)
    repository.save_paper(
        {"id": "paper-1", "owner_id": "user-1", "pdf_storage_key": key},
        [],
    )

    repository.delete_paper("paper-1", owner_id="user-1")

    with pytest.raises(FileNotFoundError):
        storage.read_bytes(key)
