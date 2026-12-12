import argparse
import hashlib
import logging
from pathlib import Path

from app.config import DATA_DIR, settings
from app.services.file_storage import file_storage
from app.services.storage import repository


logger = logging.getLogger(__name__)


def _safe_local_path(root: Path, *parts: str) -> Path:
    resolved_root = root.resolve()
    resolved_path = resolved_root.joinpath(*parts).resolve()
    if resolved_path == resolved_root or resolved_root not in resolved_path.parents:
        raise ValueError("Invalid local migration path")
    return resolved_path


def _store_and_verify(source: Path, object_key: str) -> None:
    source_bytes = source.read_bytes()
    file_storage.upload_file(source, object_key)
    stored_bytes = file_storage.read_bytes(object_key)
    if hashlib.sha256(stored_bytes).digest() != hashlib.sha256(source_bytes).digest():
        raise RuntimeError(f"Database verification failed for {object_key}.")


def migrate_files(delete_local: bool = False) -> int:
    if settings.storage_backend != "database":
        raise SystemExit("Set STORAGE_BACKEND=database before migrating files.")
    if not settings.database_url:
        raise SystemExit(
            "Set DATABASE_URL to the target database before migrating local files."
        )

    migrated = 0
    for paper, chunks in repository.load_papers():
        paper_id = paper["id"]
        owner_id = paper.get("owner_id", "local")
        pdf_path = _safe_local_path(DATA_DIR / "papers", f"{paper_id}.pdf")
        pdf_key = file_storage.paper_key(paper_id, owner_id)
        if pdf_path.is_file():
            _store_and_verify(pdf_path, pdf_key)
        else:
            try:
                file_storage.read_bytes(pdf_key)
            except FileNotFoundError as exc:
                raise RuntimeError(
                    f"Could not find the PDF locally or in the database for paper {paper_id}."
                ) from exc
        paper["pdf_storage_key"] = pdf_key

        migrated_figures = []
        local_figure_paths = []
        for figure in paper.get("figures", []):
            figure_path = _safe_local_path(
                DATA_DIR / "figures",
                paper_id,
                figure["filename"],
            )
            object_key = file_storage.figure_key(
                paper_id,
                owner_id,
                figure["filename"],
            )
            if figure_path.is_file():
                _store_and_verify(figure_path, object_key)
                local_figure_paths.append(figure_path)
            else:
                try:
                    file_storage.read_bytes(object_key)
                except FileNotFoundError:
                    logger.warning(
                        "Skipping figure with no local or database file for paper %s.",
                        paper_id,
                    )
                    continue
            figure["storage_key"] = object_key
            migrated_figures.append(figure)
        paper["figures"] = migrated_figures

        text_path = _safe_local_path(
            DATA_DIR / "extracted_text",
            f"{paper_id}.txt",
        )
        text_key = file_storage.text_key(paper_id, owner_id)
        if text_path.is_file():
            _store_and_verify(text_path, text_key)
            paper["text_storage_key"] = text_key
        else:
            try:
                file_storage.read_bytes(text_key)
            except FileNotFoundError:
                paper.pop("text_storage_key", None)
            else:
                paper["text_storage_key"] = text_key

        repository.save_paper(paper, chunks)
        migrated += 1
        if delete_local:
            for path in [pdf_path, text_path, *local_figure_paths]:
                if path.is_file():
                    path.unlink()
            for folder in {
                pdf_path.parent,
                text_path.parent,
                _safe_local_path(DATA_DIR / "figures", paper_id),
            }:
                try:
                    folder.rmdir()
                except OSError:
                    pass
        logger.info("Migrated database files for paper %s.", paper_id)

    logger.info("Migrated files for %s paper(s).", migrated)
    return migrated


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Move local ResearchIQ files into the configured database."
    )
    parser.add_argument(
        "--delete-local",
        action="store_true",
        help="Delete each local source file after its database copy is verified.",
    )
    args = parser.parse_args()
    migrate_files(delete_local=args.delete_local)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
