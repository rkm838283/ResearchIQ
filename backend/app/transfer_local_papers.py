import argparse
import logging

from app.services.file_storage import file_storage
from app.services.storage import repository


logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Assign existing local papers to one Supabase account."
    )
    parser.add_argument("user_id", help="Supabase account UUID")
    user_id = parser.parse_args().user_id

    transferred = 0
    for paper, chunks in repository.load_papers():
        if paper.get("owner_id", "local") != "local":
            continue

        paper_id = paper["id"]
        source_keys = []
        target_keys = []
        try:
            pdf_source_key = paper.get("pdf_storage_key") or file_storage.paper_key(
                paper_id,
                "local",
            )
            pdf_target_key = file_storage.paper_key(paper_id, user_id)
            pdf_content = file_storage.read_bytes(pdf_source_key)
            file_storage.upload_bytes(pdf_content, pdf_target_key, "application/pdf")
            source_keys.append(pdf_source_key)
            target_keys.append(pdf_target_key)
            paper["pdf_storage_key"] = pdf_target_key

            for figure in paper.get("figures", []):
                source_key = figure.get("storage_key") or file_storage.figure_key(
                    paper_id,
                    "local",
                    figure["filename"],
                )
                target_key = file_storage.figure_key(
                    paper_id,
                    user_id,
                    figure["filename"],
                )
                content = file_storage.read_bytes(source_key)
                file_storage.upload_bytes(content, target_key)
                source_keys.append(source_key)
                target_keys.append(target_key)
                figure["storage_key"] = target_key

            text_source_key = paper.get("text_storage_key") or file_storage.text_key(
                paper_id,
                "local",
            )
            try:
                text_content = file_storage.read_bytes(text_source_key)
            except FileNotFoundError:
                paper.pop("text_storage_key", None)
            else:
                text_target_key = file_storage.text_key(paper_id, user_id)
                file_storage.upload_bytes(text_content, text_target_key, "text/plain")
                source_keys.append(text_source_key)
                target_keys.append(text_target_key)
                paper["text_storage_key"] = text_target_key

            paper["owner_id"] = user_id
            repository.save_paper(paper, chunks)
        except Exception:
            try:
                file_storage.delete_many(target_keys)
            except Exception:
                logger.exception("Could not roll back transferred files for %s", paper_id)
            raise
        file_storage.delete_many(source_keys)
        transferred += 1
    logger.info("Assigned %s local paper(s) to user %s", transferred, user_id)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
