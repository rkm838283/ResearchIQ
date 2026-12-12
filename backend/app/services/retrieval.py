from typing import List
from .vector_store import VectorStore


def retrieve(
    store: VectorStore,
    query: str,
    paper_ids: List[str],
    top_k: int = 5,
    owner_id: str | None = None,
) -> List[dict]:
    return store.search(query, paper_ids, top_k, owner_id=owner_id)
