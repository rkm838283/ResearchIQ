import logging
import math
import re
from collections import Counter
from typing import List

import numpy as np

from .embedding_service import EmbeddingService

logger = logging.getLogger(__name__)


class VectorStore:
    _stop_words = {
        "a", "about", "after", "all", "an", "and", "are", "as", "at", "be",
        "by", "can", "could", "did", "do", "does", "for", "from", "give",
        "how", "i", "in", "into", "is", "it", "its", "of", "on", "or", "please",
        "show", "tell", "that", "the", "their", "there", "these", "this", "those",
        "to", "was", "we", "were", "what", "when", "where", "which", "who",
        "why", "with", "would",
    }
    _concept_terms = {
        "method": {"methodology", "approach", "design", "procedure", "technique", "experiment", "experimental", "trial", "protocol"},
        "methodology": {"method", "approach", "design", "procedure", "technique", "experiment", "experimental", "trial", "protocol"},
        "approach": {"method", "methodology", "design", "technique", "experiment"},
        "finding": {"result", "outcome", "conclusion", "found", "demonstrate"},
        "findings": {"result", "results", "outcome", "outcomes", "conclusion", "found", "demonstrate"},
        "result": {"finding", "outcome", "performance", "improve", "reduction", "increase", "significant"},
        "results": {"findings", "outcomes", "performance", "improve", "reduction", "increase", "significant"},
        "contribution": {"propose", "proposed", "introduce", "novel", "develop", "present"},
        "summarize": {"finding", "findings", "result", "results", "contribution", "conclusion", "demonstrate"},
        "summary": {"finding", "findings", "result", "results", "contribution", "conclusion", "demonstrate"},
        "limitation": {"limitations", "weakness", "challenge", "drawback", "future work"},
        "limitations": {"limitation", "weakness", "challenges", "drawbacks", "future work"},
        "dataset": {"data", "corpus", "sample"},
        "datasets": {"data", "corpora", "samples"},
    }
    _semantic_threshold = 0.58

    def __init__(self):
        self.embeddings = EmbeddingService()
        self.records: List[dict] = []
        self._tokens: List[List[str]] = []
        self._vectors: List[np.ndarray | None] = []
        self.last_search_warning: str | None = None

    def clear(self) -> None:
        self.records.clear()
        self._tokens.clear()
        self._vectors.clear()
        self.last_search_warning = None

    def cached_vector(self, chunk: dict, accepted_models: set[str]):
        cached = chunk.get("embedding")
        if (
            chunk.get("embedding_model") not in accepted_models
            or not isinstance(cached, list)
            or len(cached) != self.embeddings.dimensions
        ):
            return None
        try:
            candidate = np.asarray(cached, dtype=np.float32)
        except (TypeError, ValueError):
            return None
        return candidate if np.isfinite(candidate).all() else None

    def restore(self, paper_id: str, chunks: List[dict], owner_id: str = "local") -> None:
        accepted_models = {
            self.embeddings.model_name,
            self.embeddings.local_model_name,
        }
        for chunk in chunks:
            embedding_model = chunk.get("embedding_model")
            vector = self.cached_vector(chunk, accepted_models)
            self.records.append({
                "paper_id": paper_id,
                "owner_id": owner_id,
                "text": chunk["text"],
                "page": chunk["page"],
                "embedding_model": embedding_model,
            })
            self._tokens.append(self._tokenize(chunk["text"]))
            self._vectors.append(vector)

    def add(
        self,
        paper_id: str,
        chunks: List[dict],
        owner_id: str = "local",
    ) -> List[dict]:
        model_name = self.embeddings.model_name
        local_model_name = self.embeddings.local_model_name
        accepted_models = {model_name, local_model_name}
        prepared_chunks = [dict(chunk) for chunk in chunks]
        missing_indices = []
        vectors = [None] * len(prepared_chunks)
        for index, chunk in enumerate(prepared_chunks):
            vectors[index] = self.cached_vector(chunk, accepted_models)
            if vectors[index] is None:
                missing_indices.append(index)

        if missing_indices:
            missing_texts = [prepared_chunks[index]["text"] for index in missing_indices]
            generated_model = model_name
            try:
                generated = self.embeddings.embed_many(missing_texts)
            except RuntimeError as exc:
                generated = self.embeddings.embed_many_local(missing_texts)
                generated_model = local_model_name
                logger.warning(
                    "Could not create Gemini embeddings for paper %s; using local embeddings: %s",
                    paper_id,
                    str(exc),
                )
            for vector_index, chunk_index in enumerate(missing_indices):
                vector = generated[vector_index]
                vectors[chunk_index] = vector
                prepared_chunks[chunk_index]["embedding"] = vector.tolist()
                prepared_chunks[chunk_index]["embedding_model"] = generated_model

        for chunk, vector in zip(prepared_chunks, vectors):
            self.records.append({
                "paper_id": paper_id,
                "owner_id": owner_id,
                "text": chunk["text"],
                "page": chunk["page"],
                "embedding_model": chunk.get("embedding_model", model_name),
            })
            self._tokens.append(self._tokenize(chunk["text"]))
            self._vectors.append(vector)
        return prepared_chunks

    def search(
        self,
        query: str,
        paper_ids: List[str],
        top_k: int = 5,
        owner_id: str | None = None,
    ) -> List[dict]:
        self.last_search_warning = None
        if not self.records:
            return []
        allowed = set(paper_ids)
        query_terms = self._query_terms(query)
        candidates = [
            (index, record, tokens)
            for index, (record, tokens) in enumerate(zip(self.records, self._tokens))
            if (not allowed or record["paper_id"] in allowed)
            and (owner_id is None or record["owner_id"] == owner_id)
        ]
        if not candidates:
            return []

        needs_reindex = any(self._vectors[index] is None for index, _, _ in candidates)
        warnings = []
        if needs_reindex:
            warnings.append(
                "Some paper chunks need embedding reindexing; keyword retrieval is used for them."
            )
        document_frequency = Counter(
            term
            for _, _, tokens in candidates
            for term in set(tokens)
        )
        average_length = sum(len(tokens) for _, _, tokens in candidates) / len(candidates)
        lexical_scores = {}
        matched_by_index = {}
        for index, _, tokens in candidates:
            frequencies = Counter(tokens)
            length = len(tokens)
            score = 0.0
            matched_terms = []
            for term, query_weight in query_terms.items():
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                matched_terms.append(term)
                inverse_frequency = math.log(
                    1 + (len(candidates) - document_frequency[term] + 0.5)
                    / (document_frequency[term] + 0.5)
                )
                denominator = frequency + 1.5 * (
                    1 - 0.75 + 0.75 * length / max(average_length, 1)
                )
                score += query_weight * inverse_frequency * (
                    frequency * 2.5 / denominator
                )
            if matched_terms:
                score *= (
                    0.5
                    + sum(query_terms[term] for term in matched_terms)
                    / max(sum(query_terms.values()), 1)
                )
            lexical_scores[index] = score
            matched_by_index[index] = matched_terms

        query_vectors = {}
        candidate_models = {
            record.get("embedding_model")
            for index, record, _ in candidates
            if self._vectors[index] is not None
        }
        active_model = self.embeddings.model_name
        local_model = self.embeddings.local_model_name
        if active_model == local_model and local_model in candidate_models:
            query_vectors[local_model] = self.embeddings.embed_local(query)
        elif active_model in candidate_models:
            try:
                query_vectors[active_model] = self.embeddings.embed(
                    query,
                    task_type="RETRIEVAL_QUERY",
                )
            except RuntimeError as exc:
                warnings.append(
                    "Gemini query embeddings are unavailable; local vectors and keyword matches were used."
                )
                logger.warning("Gemini embeddings are unavailable during search: %s", str(exc))
        if active_model != local_model and local_model in candidate_models:
            query_vectors[local_model] = self.embeddings.embed_local(query)
        if warnings:
            self.last_search_warning = " ".join(warnings)
            logger.warning(self.last_search_warning)
        max_lexical_score = max(lexical_scores.values(), default=0.0)
        ranked = []
        for index, record, _ in candidates:
            vector = self._vectors[index]
            query_vector = query_vectors.get(record.get("embedding_model"))
            semantic_score = (
                float(vector @ query_vector)
                if vector is not None and query_vector is not None
                else 0.0
            )
            lexical_score = lexical_scores[index]
            if semantic_score < self._semantic_threshold and lexical_score <= 0:
                continue
            normalized_lexical = (
                lexical_score / max_lexical_score if max_lexical_score else 0.0
            )
            combined_score = (
                normalized_lexical
                if query_vector is None
                else 0.7 * max(semantic_score, 0.0) + 0.3 * normalized_lexical
            )
            ranked.append((
                combined_score,
                index,
                record,
                matched_by_index[index],
                semantic_score,
            ))
        ranked.sort(key=lambda item: (-item[0], item[1]))
        return [
            {
                **record,
                "score": round(score, 4),
                "semantic_score": round(semantic_score, 4),
                "matched_terms": matched_terms,
            }
            for score, _, record, matched_terms, semantic_score in ranked[:top_k]
        ]

    def remove(self, paper_id: str, owner_id: str | None = None) -> None:
        retained = [
            (record, tokens, vector)
            for record, tokens, vector in zip(self.records, self._tokens, self._vectors)
            if record["paper_id"] != paper_id
            or (owner_id is not None and record["owner_id"] != owner_id)
        ]
        self.records = [record for record, _, _ in retained]
        self._tokens = [tokens for _, tokens, _ in retained]
        self._vectors = [vector for _, _, vector in retained]

    @classmethod
    def _tokenize(cls, text: str) -> List[str]:
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        normalized = []
        for token in tokens:
            if token.endswith("ies") and len(token) > 4:
                token = token[:-3] + "y"
            elif token.endswith("ing") and len(token) > 5:
                token = token[:-3]
            elif token.endswith("ed") and len(token) > 4:
                token = token[:-2]
            elif token.endswith("s") and not token.endswith("ss") and len(token) > 3:
                token = token[:-1]
            normalized.append(token)
        return normalized

    @classmethod
    def _query_terms(cls, query: str) -> dict:
        terms = [
            token for token in cls._tokenize(query)
            if token not in cls._stop_words
        ]
        expanded = Counter(terms)
        for term in terms:
            for related in cls._concept_terms.get(term, set()):
                expanded[related] += 0.65
        return dict(expanded)
