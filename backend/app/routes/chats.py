from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Path, Response

from app.models.schemas import ChatUpsertRequest
from app.services.auth import current_user_id
from app.services.storage import repository

router = APIRouter(prefix="/api/chats", tags=["chats"])


@router.get("")
def list_chats(owner_id: str = Depends(current_user_id)):
    return {"chats": repository.load_chats(owner_id)}


@router.put("/{chat_id}")
def save_chat(
    request: ChatUpsertRequest,
    chat_id: str = Path(min_length=1, max_length=64),
    owner_id: str = Depends(current_user_id),
):
    updated_at = datetime.now(timezone.utc).isoformat()
    messages = [
        message.model_dump(by_alias=True, exclude_none=True)
        for message in request.messages
    ]
    repository.save_chat(
        chat_id,
        owner_id,
        request.title,
        updated_at,
        messages,
    )
    return {
        "chat": {
            "id": chat_id,
            "title": request.title,
            "updated_at": updated_at,
            "messages": messages,
        }
    }


@router.delete("/{chat_id}", status_code=204)
def remove_chat(
    chat_id: str = Path(min_length=1, max_length=64),
    owner_id: str = Depends(current_user_id),
):
    repository.delete_chat(chat_id, owner_id)
    return Response(status_code=204)


@router.delete("", status_code=204)
def clear_chats(owner_id: str = Depends(current_user_id)):
    repository.delete_chats(owner_id)
    return Response(status_code=204)
