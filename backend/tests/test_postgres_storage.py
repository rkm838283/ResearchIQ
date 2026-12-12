import json

from app.services.storage import ResearchRepository


class FakeCursor:
    def __init__(self, rows=(), queries=None):
        self.rows = rows
        self.queries = queries if queries is not None else []

    def fetchall(self):
        return list(self.rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def executemany(self, query, parameters):
        self.queries.append((query, list(parameters)))


class FakeConnection:
    def __init__(self, rows=()):
        self.rows = rows
        self.queries = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, query, parameters=None):
        self.queries.append((query, parameters))
        return FakeCursor(self.rows)

    def cursor(self):
        return FakeCursor(queries=self.queries)

    def commit(self):
        pass


def test_postgres_repository_uses_jsonb_and_round_trips_records(monkeypatch):
    paper = {"id": "paper-1", "title": "PostgreSQL paper", "owner_id": "user-1"}
    chunks = [{"text": "stored content", "page": 1}]
    connection = FakeConnection(rows=[(paper, chunks, "user-1")])
    repository = ResearchRepository(database_url="postgresql://example.invalid/research")
    monkeypatch.setattr(repository, "_postgres_connection", lambda: connection)

    repository.save_paper(paper, chunks)
    restored = repository.load_papers()
    repository.delete_paper("paper-1")

    save_query, save_parameters = next(
        query for query in connection.queries
        if "INSERT INTO researchiq_internal.papers" in query[0]
    )
    assert "JSONB" in save_query or any(
        "JSONB NOT NULL" in query for query, _parameters in connection.queries
    )
    assert save_parameters == (
        "paper-1",
        json.dumps(paper, ensure_ascii=False),
        json.dumps(chunks, ensure_ascii=False),
        "user-1",
        None,
    )
    assert restored == [(paper, chunks)]
    assert any(
        "DELETE FROM researchiq_internal.papers" in query
        for query, _parameters in connection.queries
    )
    assert sum(
        "CREATE SCHEMA IF NOT EXISTS researchiq_internal" in query
        for query, _parameters in connection.queries
    ) == 1


def test_postgres_delete_is_scoped_to_owner(monkeypatch):
    connection = FakeConnection()
    repository = ResearchRepository(database_url="postgresql://example.invalid/research")
    monkeypatch.setattr(repository, "_postgres_connection", lambda: connection)

    repository.delete_paper("paper-1", owner_id="user-1")

    delete_query, parameters = next(
        query for query in connection.queries if query[0].lstrip().startswith("DELETE")
    )
    assert "owner_id = %s" in delete_query
    assert parameters == ("paper-1", "user-1")


def test_postgres_file_batch_uses_one_executemany_operation(monkeypatch):
    connection = FakeConnection()
    repository = ResearchRepository(database_url="postgresql://example.invalid/research")
    monkeypatch.setattr(repository, "_postgres_connection", lambda: connection)

    repository.store_files([
        ("papers/user-1/paper-1.pdf", "user-1", "paper-1", "application/pdf", b"pdf"),
        ("extracted_text/user-1/paper-1.txt", "user-1", "paper-1", "text/plain", b"text"),
    ])

    batch_query, batch_parameters = next(
        query for query in connection.queries
        if "INSERT INTO researchiq_internal.files" in query[0]
        and isinstance(query[1], list)
    )
    assert len(batch_parameters) == 2
    assert batch_parameters[0][0] == "papers/user-1/paper-1.pdf"
    assert batch_parameters[1][0] == "extracted_text/user-1/paper-1.txt"


def test_postgres_chat_history_queries_are_owner_scoped(monkeypatch):
    message = {"role": "user", "text": "Question"}
    connection = FakeConnection(rows=[
        ("chat-1", "Research question", "2026-12-12T10:00:00+00:00", [message]),
    ])
    repository = ResearchRepository(database_url="postgresql://example.invalid/research")
    monkeypatch.setattr(repository, "_postgres_connection", lambda: connection)

    repository.save_chat("chat-1", "user-a", "Research question", "2026-12-12T10:00:00+00:00", [message])
    assert repository.load_chats("user-a")[0]["messages"] == [message]
    repository.delete_chat("chat-1", "user-a")
    repository.delete_chats("user-a")

    assert any(
        "ON CONFLICT (owner_id, id)" in query
        and parameters[1] == "user-a"
        for query, parameters in connection.queries
    )
    scoped_queries = [
        (query, parameters)
        for query, parameters in connection.queries
        if "researchiq_internal.chats" in query
    ]
    assert any("WHERE owner_id = %s" in query for query, _ in scoped_queries)
    assert any("WHERE id = %s AND owner_id = %s" in query for query, _ in scoped_queries)
