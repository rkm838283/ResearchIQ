import app.transfer_local_papers as transfer
import pytest

from app.services.file_storage import file_storage
from app.services.storage import ResearchRepository


def test_transfer_moves_local_paper_files_to_user_namespace(
    monkeypatch,
    tmp_path,
):
    repository = ResearchRepository(tmp_path / "research.sqlite3")
    monkeypatch.setattr(transfer, "repository", repository)
    monkeypatch.setattr(file_storage, "repository", repository)
    monkeypatch.setattr("sys.argv", ["transfer_local_papers", "user-1"])
    paper_id = "paper-1"
    pdf_key = file_storage.paper_key(paper_id, "local")
    figure_key = file_storage.figure_key(paper_id, "local", "figure.png")
    text_key = file_storage.text_key(paper_id, "local")
    file_storage.upload_bytes(b"pdf", pdf_key, "application/pdf")
    file_storage.upload_bytes(b"figure", figure_key, "image/png")
    file_storage.upload_bytes(b"text", text_key, "text/plain")
    repository.save_paper(
        {
            "id": paper_id,
            "owner_id": "local",
            "pdf_storage_key": pdf_key,
            "text_storage_key": text_key,
            "figures": [
                {"filename": "figure.png", "storage_key": figure_key},
            ],
        },
        [],
    )

    transfer.main()

    paper = repository.load_papers("user-1")[0][0]
    assert paper["pdf_storage_key"] == file_storage.paper_key(paper_id, "user-1")
    assert paper["text_storage_key"] == file_storage.text_key(paper_id, "user-1")
    assert paper["figures"][0]["storage_key"] == file_storage.figure_key(
        paper_id,
        "user-1",
        "figure.png",
    )
    assert file_storage.read_bytes(paper["pdf_storage_key"]) == b"pdf"
    assert file_storage.read_bytes(paper["text_storage_key"]) == b"text"
    assert file_storage.read_bytes(paper["figures"][0]["storage_key"]) == b"figure"
    for old_key in (pdf_key, text_key, figure_key):
        with pytest.raises(FileNotFoundError):
            file_storage.read_bytes(old_key)
