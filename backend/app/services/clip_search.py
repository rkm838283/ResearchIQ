"""Local CLIP search. Neither images nor passages go to the model host."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from threading import Lock

import numpy as np
from PIL import Image, ImageOps

from app.config import DATA_DIR
from app.services.file_storage import file_storage


search_lock = Lock()


@lru_cache(maxsize=2)
def encoder(kind):
    from fastembed import ImageEmbedding, TextEmbedding

    model = ImageEmbedding if kind == "vision" else TextEmbedding
    return model(f"Qdrant/clip-ViT-B-32-{kind}", cache_dir=str(DATA_DIR / "clip"))


def decode_image(data, query=False):
    with Image.open(BytesIO(data)) as image:
        if query and image.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValueError("Unsupported image")
        if image.width * image.height > 16_000_000:
            raise ValueError("Too many pixels")
        return ImageOps.exif_transpose(image).convert("RGB")


def encode(kind, inputs):
    matrix = np.stack(list(encoder(kind).embed(inputs, batch_size=8))).astype("<f4")
    lengths = np.linalg.norm(matrix, axis=1, keepdims=True)
    if matrix.shape != (len(inputs), 512) or not np.isfinite(lengths).all() or (lengths == 0).any():
        raise RuntimeError("Invalid CLIP output")
    return matrix / lengths


def indexed_vectors(paper, owner, kind, items):
    # Cache derived vectors alongside the paper so paper deletion removes them.
    identities = [item["storage_key"] if kind == "vision" else item["text"] for item in items]
    digest = sha256(repr(identities).encode()).hexdigest()
    key = file_storage.figure_key(paper["id"], owner, f".clip-b32-v1-{kind}-{digest}.bin")
    try:
        data = file_storage.read_bytes(key)
        if len(data) == len(items) * 512 * 4:
            cached = np.frombuffer(data, dtype="<f4").reshape(-1, 512)
            if np.isfinite(cached).all():
                return cached
    except FileNotFoundError:
        pass

    if kind == "text":
        matrix = encode(kind, identities)
    else:
        rows = []
        for object_key in identities:
            try:
                image = decode_image(file_storage.read_bytes(object_key))
            except (OSError, ValueError, Image.DecompressionBombError):
                rows.append(np.zeros(512, dtype="<f4"))
                continue
            rows.append(encode(kind, [image])[0])
        matrix = np.stack(rows)
    file_storage.upload_bytes(matrix.tobytes(), key)
    return matrix


def search(papers, owner, records, text, image):
    query = encode("vision", [image])[0] if image is not None else encode("text", [text])[0]
    results = {"figures": [], "passages": [], "skipped": 0}
    for paper in papers:
        pid = paper["id"]
        figures = [
            {"page": f["page"], "caption": f.get("caption", ""),
             "url": f"/api/papers/{pid}/figures/{i}",
             "storage_key": f.get("storage_key") or file_storage.figure_key(pid, owner, f["filename"])}
            for i, f in enumerate(paper.get("figures", []))
        ]
        # CLIP's text window is short. Index short spans separately from the RAG vectors.
        passages = []
        if image is not None:
            for record in records.get(pid, []):
                words = record["text"].split()
                for start in range(0, len(words), 40):
                    passages.append({"page": record["page"], "text": " ".join(words[start:start+40])})
        for kind, group, items in (("vision", "figures", figures), ("text", "passages", passages)):
            if not items:
                continue
            vectors = indexed_vectors(paper, owner, kind, items)
            for item, vector, score in zip(items, vectors, vectors @ query):
                if not vector.any():
                    results["skipped"] += 1
                    continue
                item.pop("storage_key", None)
                results[group].append(dict(item, paper_id=pid, title=paper["title"], score=round(float(score), 4)))
    for group in ("figures", "passages"):
        results[group] = sorted(results[group], key=lambda r: -r["score"])[:6]
    return results
