import argparse
import json
import logging
import tempfile
import zipfile
from pathlib import Path

from app.services.file_storage import file_storage
from app.services.storage import repository


logger = logging.getLogger(__name__)
BACKUP_VERSION = 1


def _paper_object_keys(paper: dict) -> dict:
    paper_id = paper["id"]
    owner_id = paper.get("owner_id", "local")
    keys = {
        "pdf": paper.get("pdf_storage_key")
        or file_storage.paper_key(paper_id, owner_id),
        "text": paper.get("text_storage_key")
        or file_storage.text_key(paper_id, owner_id),
        "figures": [
            figure.get("storage_key")
            or file_storage.figure_key(paper_id, owner_id, figure["filename"])
            for figure in paper.get("figures", [])
        ],
    }
    return keys


def create_backup(output_path: Path) -> int:
    papers = repository.load_papers()
    file_records = []
    paper_records = []
    for paper, chunks in papers:
        keys = _paper_object_keys(paper)
        paper_records.append({
            "paper": paper,
            "chunks": chunks,
            "file_keys": keys,
        })
        required_keys = [keys["pdf"], *keys["figures"]]
        optional_keys = [keys["text"]]
        for key in required_keys:
            file_records.append({"key": key, "required": True})
        for key in optional_keys:
            file_records.append({"key": key, "required": False})

    output_path.parent.mkdir(parents=True, exist_ok=True)
    archived_files = []
    with zipfile.ZipFile(
        output_path,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=1,
    ) as archive:
        for index, record in enumerate(file_records):
            try:
                content = file_storage.read_bytes(record["key"])
            except FileNotFoundError:
                if record["required"]:
                    raise RuntimeError(
                        f"Required stored file is missing: {record['key']}"
                    )
                logger.warning("Skipping missing optional extracted-text file.")
                continue
            archive_path = f"objects/{index}"
            archive.writestr(archive_path, content)
            archived_files.append({"key": record["key"], "path": archive_path})
        archive.writestr(
            "manifest.json",
            json.dumps({
                "version": BACKUP_VERSION,
                "papers": paper_records,
                "files": archived_files,
            }, ensure_ascii=False),
        )
    return len(papers)


def restore_backup(backup_path: Path, replace_existing: bool = False) -> int:
    with zipfile.ZipFile(backup_path) as archive:
        try:
            manifest = json.loads(archive.read("manifest.json"))
        except (KeyError, json.JSONDecodeError) as exc:
            raise ValueError("Backup is missing a valid manifest.") from exc
        if manifest.get("version") != BACKUP_VERSION:
            raise ValueError("Backup version is not supported.")

        current_ids = {paper["id"] for paper, _chunks in repository.load_papers()}
        restored_ids = {
            entry["paper"]["id"] for entry in manifest.get("papers", [])
        }
        conflicts = current_ids.intersection(restored_ids)
        if conflicts and not replace_existing:
            raise ValueError(
                "Backup contains paper IDs that already exist. Re-run with --replace "
                "to overwrite those records."
            )

        file_paths = {
            item["key"]: item["path"]
            for item in manifest.get("files", [])
        }
        restored = 0
        with tempfile.TemporaryDirectory(prefix="researchiq-restore-") as temp_dir:
            temp_root = Path(temp_dir)
            for entry in manifest.get("papers", []):
                paper = entry["paper"]
                chunks = entry["chunks"]
                source_keys = entry["file_keys"]
                paper_id = paper["id"]
                owner_id = paper.get("owner_id", "local")
                target_pdf_key = file_storage.paper_key(paper_id, owner_id)
                paper["pdf_storage_key"] = target_pdf_key
                _restore_object(
                    archive,
                    file_paths,
                    source_keys["pdf"],
                    target_pdf_key,
                    temp_root,
                )

                for figure, source_key in zip(
                    paper.get("figures", []),
                    source_keys.get("figures", []),
                ):
                    target_key = file_storage.figure_key(
                        paper_id,
                        owner_id,
                        figure["filename"],
                    )
                    _restore_object(
                        archive,
                        file_paths,
                        source_key,
                        target_key,
                        temp_root,
                    )
                    figure["storage_key"] = target_key

                text_source_key = source_keys.get("text")
                if text_source_key in file_paths:
                    target_text_key = file_storage.text_key(paper_id, owner_id)
                    _restore_object(
                        archive,
                        file_paths,
                        text_source_key,
                        target_text_key,
                        temp_root,
                    )
                    paper["text_storage_key"] = target_text_key
                else:
                    paper.pop("text_storage_key", None)
                repository.save_paper(paper, chunks)
                restored += 1
    return restored


def _restore_object(
    archive: zipfile.ZipFile,
    file_paths: dict[str, str],
    source_key: str,
    target_key: str,
    temp_root: Path,
) -> None:
    member = file_paths.get(source_key)
    if member is None:
        raise ValueError(f"Backup is missing required object: {source_key}")
    try:
        data = archive.read(member)
    except KeyError as exc:
        raise ValueError(f"Backup archive is missing {member}.") from exc
    temporary_path = temp_root / f"object-{len(list(temp_root.iterdir()))}"
    temporary_path.write_bytes(data)
    file_storage.upload_file(temporary_path, target_key)


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up or restore ResearchIQ data.")
    commands = parser.add_subparsers(dest="command", required=True)
    backup_parser = commands.add_parser("create", help="Create a full data archive")
    backup_parser.add_argument(
        "--output",
        type=Path,
        default=Path("backups") / "researchiq-backup.zip",
    )
    restore_parser = commands.add_parser("restore", help="Restore a data archive")
    restore_parser.add_argument("archive", type=Path)
    restore_parser.add_argument("--replace", action="store_true")
    args = parser.parse_args()

    if args.command == "create":
        count = create_backup(args.output)
        logger.info("Backed up %s paper(s) to %s", count, args.output)
    else:
        count = restore_backup(args.archive, replace_existing=args.replace)
        logger.info("Restored %s paper(s) from %s", count, args.archive)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
