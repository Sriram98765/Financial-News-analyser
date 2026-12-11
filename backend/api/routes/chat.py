import re
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.auth import current_user_id
from backend.database.users import user_database, unavailable
from backend.services.gemini import GeminiError, generate_response

router = APIRouter(prefix="/api/chat", tags=["chat"])
MAX_MESSAGE = 4000
SCOPE_WORDS = re.compile(r"\b(financ|invest|stock|share|market|bank|bond|inflation|interest|ratio|roi|cagr|money|profit|loss|return|percent|average|probability|statistics?|algebra|equation|calculate|solve|math|number|compound|principal|currency|econom|risk|pe ratio)\w*\b", re.I)


class MessageRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(min_length=1, max_length=MAX_MESSAGE)


def _db():
    result = user_database()
    if not result: unavailable()
    return result


def _conversation_id(value: str | None):
    if not value: return None
    try: return ObjectId(value)
    except Exception as exc: raise HTTPException(status_code=422, detail="Invalid conversation id.") from exc


@router.post("/message")
def message(request: MessageRequest, user_id: str = Depends(current_user_id)):
    content = request.message.strip()
    if not content: raise HTTPException(status_code=422, detail="Message cannot be empty.")
    if not SCOPE_WORDS.search(content):
        raise HTTPException(status_code=422, detail="I can help with financial and mathematical questions only.")
    client, db = _db()
    try:
        now = datetime.now(timezone.utc)
        conversation_id = _conversation_id(request.conversation_id)
        conversation = db.chat_conversations.find_one({"_id": conversation_id, "user_id": user_id}) if conversation_id else None
        if request.conversation_id and not conversation: raise HTTPException(status_code=404, detail="Conversation not found.")
        if not conversation:
            conversation = {"user_id": user_id, "title": content[:70], "messages": [], "created_at": now, "updated_at": now}
            inserted = db.chat_conversations.insert_one(conversation); conversation["_id"] = inserted.inserted_id
        history = conversation.get("messages", [])[-24:]
        history.append({"role": "user", "content": content, "created_at": now})
        try: answer = generate_response(history)
        except GeminiError as exc: raise HTTPException(status_code=503, detail=str(exc)) from exc
        history.append({"role": "assistant", "content": answer, "created_at": datetime.now(timezone.utc)})
        db.chat_conversations.update_one({"_id": conversation["_id"], "user_id": user_id}, {"$set": {"messages": history[-48:], "updated_at": datetime.now(timezone.utc)}})
        return {"conversation_id": str(conversation["_id"]), "message": {"role": "assistant", "content": answer, "created_at": history[-1]["created_at"]}}
    finally: client.close()


@router.get("/conversations")
def conversations(page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=50), user_id: str = Depends(current_user_id)):
    client, db = _db()
    try:
        items = list(db.chat_conversations.find({"user_id": user_id}, {"title": 1, "created_at": 1, "updated_at": 1}).sort("updated_at", -1).skip((page - 1) * page_size).limit(page_size))
        return {"items": [{"id": str(item["_id"]), "title": item["title"], "created_at": item["created_at"], "updated_at": item["updated_at"]} for item in items]}
    finally: client.close()


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: str, user_id: str = Depends(current_user_id)):
    client, db = _db()
    try:
        item = db.chat_conversations.find_one({"_id": _conversation_id(conversation_id), "user_id": user_id})
        if not item: raise HTTPException(status_code=404, detail="Conversation not found.")
        return {"id": str(item["_id"]), "title": item["title"], "messages": item.get("messages", [])}
    finally: client.close()


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, user_id: str = Depends(current_user_id)):
    client, db = _db()
    try:
        result = db.chat_conversations.delete_one({"_id": _conversation_id(conversation_id), "user_id": user_id})
        if not result.deleted_count: raise HTTPException(status_code=404, detail="Conversation not found.")
        return {"ok": True}
    finally: client.close()


@router.delete("/conversations")
def clear_conversations(user_id: str = Depends(current_user_id)):
    client, db = _db()
    try:
        db.chat_conversations.delete_many({"user_id": user_id})
        return {"ok": True}
    finally: client.close()
