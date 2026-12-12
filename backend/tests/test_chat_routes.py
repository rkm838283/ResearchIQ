from fastapi.testclient import TestClient

from app.main import app
from app.routes import chats
from app.services.auth import current_user_id
from app.services.storage import ResearchRepository


def test_chat_api_scopes_history_and_deletes_to_current_user(tmp_path, monkeypatch):
    repository = ResearchRepository(tmp_path / "chats.sqlite3")
    monkeypatch.setattr(chats, "repository", repository)
    current_user = {"id": "user-a"}
    app.dependency_overrides[current_user_id] = lambda: current_user["id"]
    try:
        with TestClient(app) as client:
            saved = client.put(
                "/api/chats/chat-1",
                json={
                    "title": "A private chat",
                    "messages": [
                        {"role": "user", "text": "Question"},
                        {
                            "role": "assistant",
                            "text": "Answer",
                            "visualNotice": "No matching figure",
                        },
                    ],
                },
            )
            current_user["id"] = "user-b"
            other_users_chats = client.get("/api/chats")
            other_users_delete = client.delete("/api/chats/chat-1")
            current_user["id"] = "user-a"
            owner_chats = client.get("/api/chats")
            owner_delete = client.delete("/api/chats/chat-1")
            empty_history = client.get("/api/chats")
    finally:
        app.dependency_overrides.pop(current_user_id, None)

    assert saved.status_code == 200
    assert saved.json()["chat"]["messages"][1]["visualNotice"] == "No matching figure"
    assert other_users_chats.json() == {"chats": []}
    assert other_users_delete.status_code == 204
    assert owner_chats.json()["chats"][0]["title"] == "A private chat"
    assert owner_delete.status_code == 204
    assert empty_history.json() == {"chats": []}
