from io import BytesIO
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.routes import visual_search as route
from app.services import clip_search
from app.services.file_storage import file_storage


def png(color):
    buffer = BytesIO()
    Image.new("RGB", (224, 224), color).save(buffer, "PNG")
    return buffer.getvalue()


def test_visual_ranking_and_scope(monkeypatch):
    # Exercise actual local models when installed, otherwise use deterministic vectors.
    cache = Path(__file__).resolve().parents[1] / "data" / "clip"
    if len(list(cache.glob("models--Qdrant--clip-ViT-B-32-*/snapshots/*/model.onnx"))) == 2:
        monkeypatch.setattr(clip_search, "DATA_DIR", cache.parent)
        monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    else:
        def encode(kind, items):
            def is_red(item):
                return item == "red" if kind == "text" else item.getpixel((0, 0))[0] == 255
            return np.eye(512, dtype=np.float32)[[int(is_red(item)) for item in items]]
        monkeypatch.setattr(clip_search, "encode", encode)

    figures = []
    records = []
    for page, color in enumerate(["blue", "red"], 1):
        key = file_storage.figure_key("study", "local", color + ".png")
        file_storage.upload_bytes(png(color), key)
        figures.append({"page": page, "storage_key": key})
        records.append({"paper_id": "study", "page": page, "text": color})
    paper = {"id": "study", "title": "Colors", "figures": figures}
    monkeypatch.setattr(route, "papers", {"study": paper, "hidden": {"owner_id": "other"}})
    monkeypatch.setattr(route.store, "records", records)
    app.dependency_overrides[route.library_dependency] = lambda: None
    try:
        client = TestClient(app)
        url = "/api/visual-search"
        assert client.post(url, data={"paper_ids": "hidden", "text": "red"}).status_code == 404
        assert client.post(url, files={"image": ("x", b"broken")}).status_code == 422
        files = {"image": ("query.png", png("red"))}
        assert client.post(url, data={"text": "red"}, files=files).status_code == 422
        r = client.post(url, data={"paper_ids": "study", "text": "red"})
        assert r.status_code == 200, r.text
        assert r.json()["figures"][0]["page"] == 2
        assert r.json()["passages"] == []
        r = client.post(url, files=files)
        assert r.status_code == 200, r.text
        assert r.json()["figures"][0]["score"] == 1.0
        assert r.json()["passages"][0]["text"] == "red"
        original = clip_search.encode
        def only_query(kind, inputs):
            assert kind == "vision" and len(inputs) == 1
            return original(kind, inputs)
        monkeypatch.setattr(clip_search, "encode", only_query)
        assert client.post(url, files=files).json() == r.json()
    finally:
        app.dependency_overrides.pop(route.library_dependency)
