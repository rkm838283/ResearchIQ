import argparse
import logging
from pathlib import Path

from app.config import DATA_DIR, settings
from app.services.storage import ResearchRepository


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Copy the local SQLite paper library into PostgreSQL."
    )
    parser.add_argument(
        "--sqlite-path",
        type=Path,
        default=DATA_DIR / "vector_db" / "researchiq.sqlite3",
    )
    sqlite_path = parser.parse_args().sqlite_path
    if not settings.database_url:
        raise SystemExit("Set DATABASE_URL before migrating to PostgreSQL.")
    if not sqlite_path.is_file():
        raise SystemExit(f"SQLite source does not exist: {sqlite_path}")

    source = ResearchRepository(sqlite_path, database_url="")
    destination = ResearchRepository(database_url=settings.database_url)
    papers = source.load_papers()
    for paper, chunks in papers:
        destination.save_paper(paper, chunks)
    logging.info("Copied %s paper(s) into PostgreSQL.", len(papers))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
