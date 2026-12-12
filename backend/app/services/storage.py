from contextlib import contextmanager
import json
import sqlite3
import threading
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from app.config import DATA_DIR, settings


class DuplicatePaperError(Exception):
    pass


class ResearchRepository:
    def __init__(
        self,
        database_path: Path | None = None,
        database_url: str | None = None,
    ):
        self._postgres_schema_ready = False
        self._postgres_schema_lock = threading.Lock()
        self.database_url = (
            database_url
            if database_url is not None
            else ("" if database_path is not None else settings.database_url)
        )
        self.database_path = database_path or (
            DATA_DIR / "vector_db" / "researchiq.sqlite3"
        )
        if self.database_url:
            return
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._sqlite_connection() as connection:
            self._ensure_sqlite_schema(connection)

    @contextmanager
    def _sqlite_connection(self):
        connection = sqlite3.connect(self.database_path)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def _ensure_sqlite_schema(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS papers (
                id TEXT PRIMARY KEY,
                metadata_json TEXT NOT NULL,
                chunks_json TEXT NOT NULL,
                owner_id TEXT NOT NULL DEFAULT 'local'
            )
            """
        )
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(papers)").fetchall()
        }
        if "owner_id" not in columns:
            connection.execute(
                "ALTER TABLE papers ADD COLUMN owner_id TEXT NOT NULL DEFAULT 'local'"
            )
        if "content_hash" not in columns:
            connection.execute("ALTER TABLE papers ADD COLUMN content_hash TEXT")
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS researchiq_papers_owner_content_hash_idx
            ON papers (owner_id, content_hash)
            WHERE content_hash IS NOT NULL
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS researchiq_meta (
                key TEXT PRIMARY KEY,
                value INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT OR IGNORE INTO researchiq_meta (key, value) VALUES ('revision', 0)"
        )
        connection.execute(
            "INSERT OR IGNORE INTO researchiq_meta (key, value) VALUES ('owner_id_backfill_v1', 0)"
        )
        backfill_required = connection.execute(
            "SELECT value FROM researchiq_meta WHERE key = 'owner_id_backfill_v1'"
        ).fetchone()[0]
        if not backfill_required:
            for paper_id, metadata_json in connection.execute(
                "SELECT id, metadata_json FROM papers WHERE owner_id = 'local'"
            ).fetchall():
                metadata = ResearchRepository._decode_json(metadata_json)
                owner_id = metadata.get("owner_id", "local")
                if owner_id != "local":
                    connection.execute(
                        "UPDATE papers SET owner_id = ? WHERE id = ?",
                        (owner_id, paper_id),
                    )
            connection.execute(
                "UPDATE researchiq_meta SET value = 1 WHERE key = 'owner_id_backfill_v1'"
            )
        connection.execute(
                """
                CREATE TABLE IF NOT EXISTS researchiq_files (
                    object_key TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    paper_id TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    content BLOB NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS researchiq_files_owner_paper_idx
            ON researchiq_files (owner_id, paper_id)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS researchiq_chats (
                id TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                title TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                messages_json TEXT NOT NULL,
                PRIMARY KEY (owner_id, id)
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS researchiq_chats_owner_updated_idx
            ON researchiq_chats (owner_id, updated_at DESC)
            """
        )

    @staticmethod
    def _ensure_postgres_schema(connection) -> None:
        connection.execute(
            """
            CREATE SCHEMA IF NOT EXISTS researchiq_internal
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS researchiq_internal.papers (
                id TEXT PRIMARY KEY,
                metadata_json JSONB NOT NULL,
                chunks_json JSONB NOT NULL,
                owner_id TEXT NOT NULL DEFAULT 'local',
                content_hash TEXT
            )
            """
        )
        connection.execute(
            """
            ALTER TABLE researchiq_internal.papers
            ADD COLUMN IF NOT EXISTS owner_id TEXT NOT NULL DEFAULT 'local'
            """
        )
        connection.execute(
            """
            ALTER TABLE researchiq_internal.papers
            ADD COLUMN IF NOT EXISTS content_hash TEXT
            """
        )
        connection.execute(
            """
            UPDATE researchiq_internal.papers
            SET owner_id = metadata_json->>'owner_id'
            WHERE metadata_json ? 'owner_id'
              AND owner_id IS DISTINCT FROM metadata_json->>'owner_id'
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS researchiq_papers_owner_idx
            ON researchiq_internal.papers (owner_id)
            """
        )
        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS researchiq_papers_owner_content_hash_idx
            ON researchiq_internal.papers (owner_id, content_hash)
            WHERE content_hash IS NOT NULL
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS researchiq_internal.metadata (
                key TEXT PRIMARY KEY,
                value BIGINT NOT NULL
            )
            """
        )
        connection.execute(
            """
            INSERT INTO researchiq_internal.metadata (key, value)
            VALUES ('revision', 0)
            ON CONFLICT (key) DO NOTHING
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS researchiq_internal.files (
                object_key TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                paper_id TEXT NOT NULL,
                content_type TEXT NOT NULL,
                content BYTEA NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS researchiq_files_owner_paper_idx
            ON researchiq_internal.files (owner_id, paper_id)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS researchiq_internal.chats (
                id TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                title TEXT NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL,
                messages_json JSONB NOT NULL,
                PRIMARY KEY (owner_id, id)
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS researchiq_chats_owner_updated_idx
            ON researchiq_internal.chats (owner_id, updated_at DESC)
            """
        )

    def _ensure_postgres_schema_once(self, connection) -> None:
        if self._postgres_schema_ready:
            return
        with self._postgres_schema_lock:
            if self._postgres_schema_ready:
                return
            self._ensure_postgres_schema(connection)
            connection.commit()
            self._postgres_schema_ready = True

    def _postgres_connection(self):
        import psycopg

        return psycopg.connect(
            self.database_url,
            connect_timeout=10,
            prepare_threshold=None,
        )

    @staticmethod
    def _decode_json(value):
        return json.loads(value) if isinstance(value, str) else value

    def load_papers(self, owner_id: str | None = None) -> List[Tuple[Dict, List[dict]]]:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                query = (
                    "SELECT metadata_json, chunks_json, owner_id "
                    "FROM researchiq_internal.papers"
                )
                parameters = ()
                if owner_id is not None:
                    query += " WHERE owner_id = %s"
                    parameters = (owner_id,)
                rows = connection.execute(query + " ORDER BY id", parameters).fetchall()
        else:
            with self._sqlite_connection() as connection:
                query = "SELECT metadata_json, chunks_json, owner_id FROM papers"
                parameters = ()
                if owner_id is not None:
                    query += " WHERE owner_id = ?"
                    parameters = (owner_id,)
                rows = connection.execute(
                    query + " ORDER BY rowid",
                    parameters,
                ).fetchall()
        decoded = []
        for metadata_json, chunks_json, row_owner_id in rows:
            metadata = self._decode_json(metadata_json)
            metadata.setdefault("owner_id", row_owner_id)
            decoded.append((metadata, self._decode_json(chunks_json)))
        return decoded

    def save_paper(self, paper: Dict, chunks: List[dict]) -> None:
        metadata_json = json.dumps(paper, ensure_ascii=False)
        chunks_json = json.dumps(chunks, ensure_ascii=False)
        owner_id = paper.get("owner_id", "local")
        content_hash = paper.get("content_hash")
        if self.database_url:
            import psycopg

            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                try:
                    connection.execute(
                        """
                        INSERT INTO researchiq_internal.papers
                            (id, metadata_json, chunks_json, owner_id, content_hash)
                        VALUES (%s, %s::jsonb, %s::jsonb, %s, %s)
                        ON CONFLICT (id) DO UPDATE SET
                            metadata_json = EXCLUDED.metadata_json,
                            chunks_json = EXCLUDED.chunks_json,
                            owner_id = EXCLUDED.owner_id,
                            content_hash = EXCLUDED.content_hash
                        """,
                        (
                            paper["id"],
                            metadata_json,
                            chunks_json,
                            owner_id,
                            content_hash,
                        ),
                    )
                except psycopg.errors.UniqueViolation as exc:
                    if exc.diag.constraint_name == (
                        "researchiq_papers_owner_content_hash_idx"
                    ):
                        raise DuplicatePaperError from exc
                    raise
                connection.execute(
                    "UPDATE researchiq_internal.metadata "
                    "SET value = value + 1 WHERE key = 'revision'"
                )
            return
        with self._sqlite_connection() as connection:
            try:
                connection.execute(
                    """
                    INSERT INTO papers
                        (id, metadata_json, chunks_json, owner_id, content_hash)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        metadata_json = excluded.metadata_json,
                        chunks_json = excluded.chunks_json,
                        owner_id = excluded.owner_id,
                        content_hash = excluded.content_hash
                    """,
                    (
                        paper["id"],
                        metadata_json,
                        chunks_json,
                        owner_id,
                        content_hash,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                if "papers.owner_id, papers.content_hash" in str(exc):
                    raise DuplicatePaperError from exc
                raise
            connection.execute(
                "UPDATE researchiq_meta SET value = value + 1 WHERE key = 'revision'"
            )

    def find_paper_by_content_hash(
        self,
        content_hash: str,
        owner_id: str,
    ) -> Dict | None:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                row = connection.execute(
                    """
                    SELECT metadata_json
                    FROM researchiq_internal.papers
                    WHERE owner_id = %s AND content_hash = %s
                    """,
                    (owner_id, content_hash),
                ).fetchone()
        else:
            with self._sqlite_connection() as connection:
                row = connection.execute(
                    """
                    SELECT metadata_json
                    FROM papers
                    WHERE owner_id = ? AND content_hash = ?
                    """,
                    (owner_id, content_hash),
                ).fetchone()
        return self._decode_json(row[0]) if row else None

    def find_unhashed_papers_by_size(
        self,
        size_bytes: int,
        owner_id: str,
    ) -> List[Dict]:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                rows = connection.execute(
                    """
                    SELECT metadata_json
                    FROM researchiq_internal.papers
                    WHERE owner_id = %s AND content_hash IS NULL
                    """,
                    (owner_id,),
                ).fetchall()
        else:
            with self._sqlite_connection() as connection:
                rows = connection.execute(
                    """
                    SELECT metadata_json
                    FROM papers
                    WHERE owner_id = ? AND content_hash IS NULL
                    """,
                    (owner_id,),
                ).fetchall()
        matching = []
        for (metadata_json,) in rows:
            metadata = self._decode_json(metadata_json)
            if metadata.get("size_bytes") == size_bytes:
                matching.append(metadata)
        return matching

    def set_paper_content_hash(
        self,
        paper_id: str,
        owner_id: str,
        content_hash: str,
    ) -> None:
        if self.database_url:
            import psycopg

            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                try:
                    connection.execute(
                        """
                        UPDATE researchiq_internal.papers
                        SET content_hash = %s,
                            metadata_json = metadata_json || %s::jsonb
                        WHERE id = %s AND owner_id = %s AND content_hash IS NULL
                        """,
                        (
                            content_hash,
                            json.dumps({"content_hash": content_hash}),
                            paper_id,
                            owner_id,
                        ),
                    )
                except psycopg.errors.UniqueViolation as exc:
                    if exc.diag.constraint_name == (
                        "researchiq_papers_owner_content_hash_idx"
                    ):
                        raise DuplicatePaperError from exc
                    raise
                connection.execute(
                    "UPDATE researchiq_internal.metadata "
                    "SET value = value + 1 WHERE key = 'revision'"
                )
            return
        with self._sqlite_connection() as connection:
            row = connection.execute(
                """
                SELECT metadata_json
                FROM papers
                WHERE id = ? AND owner_id = ? AND content_hash IS NULL
                """,
                (paper_id, owner_id),
            ).fetchone()
            if not row:
                return
            metadata = self._decode_json(row[0])
            metadata["content_hash"] = content_hash
            try:
                connection.execute(
                    """
                    UPDATE papers
                    SET content_hash = ?, metadata_json = ?
                    WHERE id = ? AND owner_id = ? AND content_hash IS NULL
                    """,
                    (
                        content_hash,
                        json.dumps(metadata, ensure_ascii=False),
                        paper_id,
                        owner_id,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                if "papers.owner_id, papers.content_hash" in str(exc):
                    raise DuplicatePaperError from exc
                raise
            connection.execute(
                "UPDATE researchiq_meta SET value = value + 1 WHERE key = 'revision'"
            )

    def store_file(
        self,
        object_key: str,
        owner_id: str,
        paper_id: str,
        content_type: str,
        content: bytes,
    ) -> None:
        self.store_files([(object_key, owner_id, paper_id, content_type, content)])

    def store_files(
        self,
        objects: Iterable[Tuple[str, str, str, str, bytes]],
    ) -> None:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                with connection.cursor() as cursor:
                    cursor.executemany(
                        """
                        INSERT INTO researchiq_internal.files
                            (object_key, owner_id, paper_id, content_type, content)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (object_key) DO UPDATE SET
                            owner_id = EXCLUDED.owner_id,
                            paper_id = EXCLUDED.paper_id,
                            content_type = EXCLUDED.content_type,
                            content = EXCLUDED.content,
                            updated_at = NOW()
                        """,
                        objects,
                    )
            return
        with self._sqlite_connection() as connection:
            connection.executemany(
                """
                INSERT INTO researchiq_files
                    (object_key, owner_id, paper_id, content_type, content, updated_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(object_key) DO UPDATE SET
                    owner_id = excluded.owner_id,
                    paper_id = excluded.paper_id,
                    content_type = excluded.content_type,
                    content = excluded.content,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    (object_key, owner_id, paper_id, content_type, content)
                    for object_key, owner_id, paper_id, content_type, content in objects
                ),
            )

    def read_file(self, object_key: str, owner_id: str) -> bytes | None:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                row = connection.execute(
                    """
                    SELECT content
                    FROM researchiq_internal.files
                    WHERE object_key = %s AND owner_id = %s
                    """,
                    (object_key, owner_id),
                ).fetchone()
        else:
            with self._sqlite_connection() as connection:
                row = connection.execute(
                    """
                    SELECT content
                    FROM researchiq_files
                    WHERE object_key = ? AND owner_id = ?
                    """,
                    (object_key, owner_id),
                ).fetchone()
        return bytes(row[0]) if row else None

    def delete_files(self, objects: List[Tuple[str, str]]) -> None:
        if not objects:
            return
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                with connection.cursor() as cursor:
                    cursor.executemany(
                        """
                        DELETE FROM researchiq_internal.files
                        WHERE object_key = %s AND owner_id = %s
                        """,
                        objects,
                    )
            return
        with self._sqlite_connection() as connection:
            connection.executemany(
                """
                DELETE FROM researchiq_files
                WHERE object_key = ? AND owner_id = ?
                """,
                objects,
            )

    def save_chat(
        self,
        chat_id: str,
        owner_id: str,
        title: str,
        updated_at: str,
        messages: List[dict],
    ) -> None:
        messages_json = json.dumps(messages, ensure_ascii=False)
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                connection.execute(
                    """
                    INSERT INTO researchiq_internal.chats
                        (id, owner_id, title, updated_at, messages_json)
                    VALUES (%s, %s, %s, %s, %s::jsonb)
                    ON CONFLICT (owner_id, id) DO UPDATE SET
                        title = EXCLUDED.title,
                        updated_at = EXCLUDED.updated_at,
                        messages_json = EXCLUDED.messages_json
                    """,
                    (chat_id, owner_id, title, updated_at, messages_json),
                )
            return
        with self._sqlite_connection() as connection:
            connection.execute(
                """
                INSERT INTO researchiq_chats
                    (id, owner_id, title, updated_at, messages_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(owner_id, id) DO UPDATE SET
                    title = excluded.title,
                    updated_at = excluded.updated_at,
                    messages_json = excluded.messages_json
                """,
                (chat_id, owner_id, title, updated_at, messages_json),
            )

    def load_chats(self, owner_id: str) -> List[dict]:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                rows = connection.execute(
                    """
                    SELECT id, title, updated_at, messages_json
                    FROM researchiq_internal.chats
                    WHERE owner_id = %s
                    ORDER BY updated_at DESC, id
                    """,
                    (owner_id,),
                ).fetchall()
        else:
            with self._sqlite_connection() as connection:
                rows = connection.execute(
                    """
                    SELECT id, title, updated_at, messages_json
                    FROM researchiq_chats
                    WHERE owner_id = ?
                    ORDER BY updated_at DESC, id
                    """,
                    (owner_id,),
                ).fetchall()
        return [
            {
                "id": chat_id,
                "title": title,
                "updated_at": updated_at.isoformat()
                if hasattr(updated_at, "isoformat")
                else updated_at,
                "messages": self._decode_json(messages_json),
            }
            for chat_id, title, updated_at, messages_json in rows
        ]

    def delete_chat(self, chat_id: str, owner_id: str) -> None:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                connection.execute(
                    "DELETE FROM researchiq_internal.chats WHERE id = %s AND owner_id = %s",
                    (chat_id, owner_id),
                )
            return
        with self._sqlite_connection() as connection:
            connection.execute(
                "DELETE FROM researchiq_chats WHERE id = ? AND owner_id = ?",
                (chat_id, owner_id),
            )

    def delete_chats(self, owner_id: str) -> None:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                connection.execute(
                    "DELETE FROM researchiq_internal.chats WHERE owner_id = %s",
                    (owner_id,),
                )
            return
        with self._sqlite_connection() as connection:
            connection.execute(
                "DELETE FROM researchiq_chats WHERE owner_id = ?",
                (owner_id,),
            )

    def delete_paper(self, paper_id: str, owner_id: str | None = None) -> None:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                file_query = (
                    "DELETE FROM researchiq_internal.files WHERE paper_id = %s"
                )
                file_parameters = [paper_id]
                if owner_id is not None:
                    file_query += " AND owner_id = %s"
                    file_parameters.append(owner_id)
                connection.execute(file_query, tuple(file_parameters))
                query = "DELETE FROM researchiq_internal.papers WHERE id = %s"
                parameters = [paper_id]
                if owner_id is not None:
                    query += " AND owner_id = %s"
                    parameters.append(owner_id)
                connection.execute(query, tuple(parameters))
                connection.execute(
                    "UPDATE researchiq_internal.metadata "
                    "SET value = value + 1 WHERE key = 'revision'"
                )
            return
        with self._sqlite_connection() as connection:
            file_query = "DELETE FROM researchiq_files WHERE paper_id = ?"
            file_parameters = [paper_id]
            if owner_id is not None:
                file_query += " AND owner_id = ?"
                file_parameters.append(owner_id)
            connection.execute(file_query, tuple(file_parameters))
            query = "DELETE FROM papers WHERE id = ?"
            parameters = [paper_id]
            if owner_id is not None:
                query += " AND owner_id = ?"
                parameters.append(owner_id)
            connection.execute(query, tuple(parameters))
            connection.execute(
                "UPDATE researchiq_meta SET value = value + 1 WHERE key = 'revision'"
            )

    def get_revision(self) -> int:
        if self.database_url:
            with self._postgres_connection() as connection:
                self._ensure_postgres_schema_once(connection)
                row = connection.execute(
                    "SELECT value FROM researchiq_internal.metadata WHERE key = 'revision'"
                ).fetchone()
            return int(row[0])
        with self._sqlite_connection() as connection:
            row = connection.execute(
                "SELECT value FROM researchiq_meta WHERE key = 'revision'"
            ).fetchone()
        return int(row[0])


repository = ResearchRepository(database_url=settings.database_url)
