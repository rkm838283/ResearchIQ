import json
import sqlite3

import pytest

from app.services.storage import DuplicatePaperError, ResearchRepository
from app.services.vector_store import VectorStore


def test_paper_and_chunks_survive_repository_restart(tmp_path):
    database_path = tmp_path / "index.sqlite3"
    paper = {"id": "paper-1", "title": "Persistent paper"}
    chunks = [{"text": "persistent retrieval content", "page": 1}]

    ResearchRepository(database_path).save_paper(paper, chunks)
    restored = ResearchRepository(database_path).load_papers()

    assert restored == [({**paper, "owner_id": "local"}, chunks)]
    store = VectorStore()
    store.add(restored[0][0]["id"], restored[0][1])
    assert store.search("retrieval content", [], top_k=1)[0]["paper_id"] == "paper-1"


def test_delete_removes_persisted_paper(tmp_path):
    repository = ResearchRepository(tmp_path / "index.sqlite3")
    repository.save_paper({"id": "paper-1"}, [])

    repository.delete_paper("paper-1")

    assert repository.load_papers() == []


def test_repository_filters_papers_by_owner(tmp_path):
    repository = ResearchRepository(tmp_path / "index.sqlite3")
    repository.save_paper({"id": "paper-a", "owner_id": "user-a"}, [])
    repository.save_paper({"id": "paper-b", "owner_id": "user-b"}, [])

    assert [paper["id"] for paper, _chunks in repository.load_papers("user-a")] == ["paper-a"]
    assert repository.get_revision() == 2


def test_legacy_sqlite_owner_metadata_is_migrated_to_indexed_column(tmp_path):
    database_path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "CREATE TABLE papers (id TEXT PRIMARY KEY, metadata_json TEXT NOT NULL, chunks_json TEXT NOT NULL, owner_id TEXT NOT NULL DEFAULT 'local')"
        )
        connection.execute(
            "INSERT INTO papers VALUES (?, ?, ?, ?)",
            (
                "paper-a",
                json.dumps({"id": "paper-a", "owner_id": "user-a"}),
                "[]",
                "local",
            ),
        )

    repository = ResearchRepository(database_path)

    assert [paper["id"] for paper, _chunks in repository.load_papers("user-a")] == ["paper-a"]


def test_repository_rejects_duplicate_content_for_same_owner(tmp_path):
    repository = ResearchRepository(tmp_path / "index.sqlite3")
    content_hash = "a" * 64
    repository.save_paper(
        {"id": "paper-a", "owner_id": "user-a", "content_hash": content_hash},
        [],
    )

    assert repository.find_paper_by_content_hash(content_hash, "user-a")["id"] == "paper-a"
    with pytest.raises(DuplicatePaperError):
        repository.save_paper(
            {"id": "paper-b", "owner_id": "user-a", "content_hash": content_hash},
            [],
        )

    repository.save_paper(
        {"id": "paper-c", "owner_id": "user-b", "content_hash": content_hash},
        [],
    )


def test_chat_history_is_persisted_and_isolated_by_owner(tmp_path):
    repository = ResearchRepository(tmp_path / "index.sqlite3")
    messages = [{"role": "user", "text": "Question"}, {"role": "assistant", "text": "Answer"}]
    repository.save_chat("chat-a", "user-a", "A's chat", "2026-12-12T10:00:00+00:00", messages)
    repository.save_chat("chat-a", "user-b", "B's chat", "2026-12-12T10:01:00+00:00", [])

    assert repository.load_chats("user-a") == [{
        "id": "chat-a",
        "title": "A's chat",
        "updated_at": "2026-12-12T10:00:00+00:00",
        "messages": messages,
    }]
    repository.delete_chat("chat-a", "user-a")
    assert repository.load_chats("user-a") == []
    assert repository.load_chats("user-b")[0]["title"] == "B's chat"

    repository.save_chat("chat-b", "user-a", "Another", "2026-12-12T10:02:00+00:00", messages)
    repository.delete_chats("user-a")
    assert repository.load_chats("user-a") == []
    assert len(repository.load_chats("user-b")) == 1
