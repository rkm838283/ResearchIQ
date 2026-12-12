import logging

from app.services.storage import repository
from app.services.vector_store import VectorStore


logger = logging.getLogger(__name__)


def main() -> None:
    store = VectorStore()
    papers = repository.load_papers()
    for paper, chunks in papers:
        updated_chunks = store.add(
            paper["id"],
            chunks,
            owner_id=paper.get("owner_id", "local"),
        )
        repository.save_paper(paper, updated_chunks)
        logger.info("Reindexed paper %s (%s chunks)", paper["id"], len(chunks))
    logger.info("Reindexed %s paper(s)", len(papers))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
