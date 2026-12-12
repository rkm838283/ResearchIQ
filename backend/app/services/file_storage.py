import mimetypes
from pathlib import Path
from urllib.parse import quote, unquote

from app.services.storage import ResearchRepository, repository


class FileStorage:
    def __init__(self, repository_instance: ResearchRepository | None = None):
        self.repository = repository_instance or repository

    @staticmethod
    def paper_key(paper_id: str, owner_id: str) -> str:
        return (
            f"papers/{quote(owner_id, safe='')}/"
            f"{quote(paper_id, safe='')}.pdf"
        )

    @staticmethod
    def figure_key(paper_id: str, owner_id: str, filename: str) -> str:
        return (
            f"figures/{quote(owner_id, safe='')}/{quote(paper_id, safe='')}/"
            f"{quote(filename, safe='')}"
        )

    @staticmethod
    def text_key(paper_id: str, owner_id: str) -> str:
        return (
            f"extracted_text/{quote(owner_id, safe='')}/"
            f"{quote(paper_id, safe='')}.txt"
        )

    @staticmethod
    def _object_identity(object_key: str) -> tuple[str, str]:
        parts = object_key.split("/")
        if (
            any(part in {"", ".", ".."} for part in parts)
            or len(parts) < 3
            or parts[0] not in {"papers", "figures", "extracted_text"}
        ):
            raise ValueError("Invalid database object key")

        owner_id = unquote(parts[1])
        if not owner_id:
            raise ValueError("Invalid database object owner")
        if parts[0] == "figures" and len(parts) == 4:
            paper_id = unquote(parts[2])
        elif parts[0] in {"papers", "extracted_text"} and len(parts) == 3:
            filename = unquote(parts[2])
            extension = ".pdf" if parts[0] == "papers" else ".txt"
            if not filename.endswith(extension):
                raise ValueError("Invalid database object filename")
            paper_id = filename[:-len(extension)]
        else:
            raise ValueError("Invalid database object key")
        if not paper_id:
            raise ValueError("Invalid database object paper ID")
        return owner_id, paper_id

    def upload_file(self, source: Path, object_key: str) -> None:
        self.upload_files([(source, object_key)])

    def upload_files(self, files: list[tuple[Path, str]]) -> None:
        objects = []
        for source, object_key in files:
            owner_id, paper_id = self._object_identity(object_key)
            content_type = (
                mimetypes.guess_type(source.name)[0] or "application/octet-stream"
            )
            objects.append((source, object_key, owner_id, paper_id, content_type))
        if not objects:
            return
        self.repository.store_files(
            (
                (
                    object_key,
                    owner_id,
                    paper_id,
                    content_type,
                    source.read_bytes(),
                )
                for source, object_key, owner_id, paper_id, content_type in objects
            )
        )

    def upload_bytes(
        self,
        content: bytes,
        object_key: str,
        content_type: str = "application/octet-stream",
    ) -> None:
        owner_id, paper_id = self._object_identity(object_key)
        self.repository.store_file(
            object_key,
            owner_id,
            paper_id,
            content_type,
            content,
        )

    def read_bytes(self, object_key: str) -> bytes:
        owner_id, _paper_id = self._object_identity(object_key)
        content = self.repository.read_file(object_key, owner_id)
        if content is None:
            raise FileNotFoundError("Stored file was not found in the database.")
        return content

    def delete_many(self, object_keys: list[str]) -> None:
        objects = []
        for object_key in object_keys:
            owner_id, _paper_id = self._object_identity(object_key)
            objects.append((object_key, owner_id))
        self.repository.delete_files(objects)


file_storage = FileStorage()
