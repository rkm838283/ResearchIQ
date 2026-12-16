import hashlib
import shutil
import uuid
import logging
import threading
import tempfile
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from app.config import settings
from app.models.schemas import Paper
from app.services.auth import current_user_id
from app.services.pdf_extractor import extract_pdf
from app.services.bibliography import publication
from app.services.chunker import chunk_pages
from app.services.image_analyzer import extract_figures
from app.services.table_extractor import extract_tables
from app.services.file_storage import file_storage
from app.services.storage import DuplicatePaperError, repository
from app.services.vector_store import VectorStore

router = APIRouter(prefix="/api", tags=["upload"])
papers: dict[str, dict] = {}
store = VectorStore()
logger = logging.getLogger(__name__)
_library_loaded = False
_library_revision: int | None = None
_library_lock = threading.RLock()

def load_library(force: bool = False) -> None:
    global _library_loaded, _library_revision
    with _library_lock:
        revision = repository.get_revision()
        if _library_loaded and not force and revision == _library_revision:
            return
        saved_papers = repository.load_papers()
        papers.clear()
        store.clear()
        for saved_paper, saved_chunks in saved_papers:
            needs_save = "owner_id" not in saved_paper
            saved_paper.setdefault("owner_id", "local")
            if "doi" not in saved_paper:
                first = next((c["text"] for c in saved_chunks if c["page"] == 1), "")
                details = publication(saved_paper.get("title"), saved_paper.get("authors"),
                                      saved_paper.get("filename") or "document.pdf", first)
                for key, value in details.items():
                    if key == "title" or not saved_paper.get(key):
                        saved_paper[key] = value
            papers[saved_paper["id"]] = saved_paper
            accepted_models = {
                store.embeddings.model_name,
                store.embeddings.local_model_name,
            }
            needs_reindex = any(
                store.cached_vector(chunk, accepted_models) is None
                for chunk in saved_chunks
            )
            if needs_reindex:
                saved_chunks = store.add(
                    saved_paper["id"],
                    saved_chunks,
                    owner_id=saved_paper["owner_id"],
                )
                repository.save_paper(saved_paper, saved_chunks)
                if any(chunk.get("embedding_model") == store.embeddings.local_model_name for chunk in saved_chunks):
                    logger.info(
                        "Reindexed paper %s with local embeddings where Gemini embeddings were unavailable.",
                        saved_paper["id"],
                    )
            else:
                store.restore(
                    saved_paper["id"],
                    saved_chunks,
                    owner_id=saved_paper["owner_id"],
                )
            if needs_save and not needs_reindex:
                repository.save_paper(saved_paper, saved_chunks)
            if needs_reindex:
                continue
            if any(
                chunk.get("embedding_model") not in accepted_models
                for chunk in saved_chunks
            ):
                logger.warning(
                    "Paper %s has embeddings for an inactive model; run `python -m app.reindex_embeddings` to refresh them.",
                    saved_paper["id"],
                )
        _library_revision = repository.get_revision()
        _library_loaded = True


def library_dependency() -> None:
    load_library()


def _find_duplicate_paper(content_hash: str, owner_id: str, size_bytes: int):
    duplicate = repository.find_paper_by_content_hash(content_hash, owner_id)
    if duplicate:
        return duplicate

    for existing in repository.find_unhashed_papers_by_size(size_bytes, owner_id):
        object_key = existing.get("pdf_storage_key") or file_storage.paper_key(
            existing["id"],
            owner_id,
        )
        try:
            existing_pdf = file_storage.read_bytes(object_key)
        except FileNotFoundError:
            continue
        existing_hash = hashlib.sha256(existing_pdf).hexdigest()
        try:
            repository.set_paper_content_hash(
                existing["id"],
                owner_id,
                existing_hash,
            )
        except DuplicatePaperError:
            return repository.find_paper_by_content_hash(
                existing_hash,
                owner_id,
            ) or existing
        if existing_hash == content_hash:
            return existing
    return None


@router.post("/upload")
async def upload_paper(
    file: UploadFile = File(...),
    owner_id: str = Depends(current_user_id),
    _library_ready: None = Depends(library_dependency),
):
    with tempfile.TemporaryDirectory(prefix="researchiq-upload-") as temp_dir:
        return await _process_upload(file, owner_id, Path(temp_dir))


async def _process_upload(
    file: UploadFile,
    owner_id: str,
    working_dir: Path,
):
    global _library_revision

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    paper_id = str(uuid.uuid4())
    destination = working_dir / "paper.pdf"
    figures_dir = working_dir / "figures"
    figures_dir.mkdir()

    size_bytes = 0
    too_large = False
    content_digest = hashlib.sha256()
    with destination.open("wb") as buffer:
        while chunk := await file.read(1024 * 1024):
            size_bytes += len(chunk)
            if size_bytes > max_bytes:
                too_large = True
                break
            buffer.write(chunk)
            content_digest.update(chunk)
    if too_large:
        destination.unlink()
        raise HTTPException(
            status_code=413,
            detail="PDF exceeds the configured size limit",
        )

    content_hash = content_digest.hexdigest()
    try:
        duplicate = _find_duplicate_paper(content_hash, owner_id, size_bytes)
    except RuntimeError as exc:
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=502,
            detail="Could not verify whether this PDF was already uploaded.",
        ) from exc
    if duplicate:
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=409,
            detail="This PDF has already been uploaded.",
        )

    try:
        extracted = extract_pdf(destination)
    except Exception as exc:
        destination.unlink()
        raise HTTPException(status_code=422, detail=f"Unable to read PDF: {exc}")

    chunks = chunk_pages(extracted["pages"])
    figures, figure_warnings = extract_figures(destination, paper_id, figures_dir)
    tables, table_warnings = extract_tables(destination)
    warnings = extracted["warnings"] + figure_warnings + table_warnings
    for figure in figures:
        figure["url"] = f"/api/papers/{paper_id}/figures/{figure['index']}"
        figure["storage_key"] = file_storage.figure_key(
            paper_id,
            owner_id,
            figure["filename"],
        )

    paper = Paper(
        id=paper_id,
        owner_id=owner_id,
        title=extracted["title"],
        filename=Path(file.filename).name,
        authors=extracted["authors"],
        page_count=extracted["page_count"],
        size_bytes=size_bytes,
        ocr_pages=extracted["ocr_pages"],
        figures=figures,
        tables=tables,
        warnings=warnings,
    )

    uploaded_keys = []
    paper_key = file_storage.paper_key(paper_id, owner_id)
    text_key = file_storage.text_key(paper_id, owner_id)
    text_output = working_dir / "extracted.txt"
    try:
        indexed_chunks = store.add(paper_id, chunks, owner_id=owner_id)
        text_output.write_text(
            "\n\n".join(
                f"[Page {page['page']}]\n{page['text']}"
                for page in extracted["pages"]
            ),
            encoding="utf-8",
        )
        files_to_upload = [(destination, paper_key)]
        for figure in figures:
            local_figure = figures_dir / paper_id / figure["filename"]
            files_to_upload.append((local_figure, figure["storage_key"]))
        files_to_upload.append((text_output, text_key))
        file_storage.upload_files(files_to_upload)
        uploaded_keys.extend(object_key for _source, object_key in files_to_upload)
        paper_data = paper.model_dump()
        paper_data.update(publication(
            paper.title, paper.authors, paper.filename,
            extracted["pages"][0]["text"] if extracted["pages"] else "",
            extracted.get("publication_metadata"),
        ))
        paper_data["pdf_storage_key"] = paper_key
        paper_data["text_storage_key"] = text_key
        paper_data["content_hash"] = content_hash
        repository.save_paper(paper_data, indexed_chunks)
    except DuplicatePaperError as exc:
        store.remove(paper_id, owner_id=owner_id)
        try:
            file_storage.delete_many(uploaded_keys)
        except Exception:
            logger.exception("Could not roll back duplicate files for paper %s", paper_id)
        destination.unlink(missing_ok=True)
        text_output.unlink(missing_ok=True)
        shutil.rmtree(figures_dir / paper_id, ignore_errors=True)
        raise HTTPException(
            status_code=409,
            detail="This PDF has already been uploaded.",
        ) from exc
    except Exception as exc:
        store.remove(paper_id, owner_id=owner_id)
        try:
            file_storage.delete_many(uploaded_keys)
        except Exception:
            logger.exception("Could not roll back uploaded files for paper %s", paper_id)
        destination.unlink(missing_ok=True)
        text_output.unlink(missing_ok=True)
        shutil.rmtree(figures_dir / paper_id, ignore_errors=True)
        logger.exception("Could not persist uploaded paper %s", paper_id)
        raise HTTPException(
            status_code=502,
            detail=f"Paper upload failed while indexing or saving ({type(exc).__name__}).",
        ) from exc

    with _library_lock:
        papers[paper_id] = paper_data
        if _library_loaded and _library_revision is not None:
            _library_revision += 1
    message = "PDF uploaded and indexed"
    if warnings:
        message += f" with {len(warnings)} extraction warning(s)"
    return {"paper": paper_data, "message": message}
