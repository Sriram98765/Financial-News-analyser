from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.auth import current_user_id
from backend.database.users import user_database, unavailable

router = APIRouter(prefix="/api/history", tags=["history"])

class HistoryCreate(BaseModel):
    analysis_type: str = Field(min_length=1, max_length=60)
    company_name: str | None = None
    ticker: str | None = None
    search_query: str | None = None
    sentiment_summary: str | None = None
    article_count: int = 0
    analysis_result: dict | None = None


def _db():
    result = user_database()
    if not result:
        unavailable()
    return result


@router.get("")
def list_history(q: str | None = None, analysis_type: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=50), user_id: str = Depends(current_user_id)):
    client, db = _db()
    try:
        query = {"user_id": user_id}
        if analysis_type: query["analysis_type"] = analysis_type
        if q: query["$or"] = [{"company_name": {"$regex": q, "$options": "i"}}, {"ticker": {"$regex": q, "$options": "i"}}, {"search_query": {"$regex": q, "$options": "i"}}]
        total = db.analysis_history.count_documents(query)
        items = list(db.analysis_history.find(query).sort("created_at", -1).skip((page - 1) * page_size).limit(page_size))
        for item in items: item["id"] = str(item.pop("_id")); item.pop("user_id", None)
        return {"items": items, "total": total, "page": page, "page_size": page_size}
    finally: client.close()

@router.post("", status_code=201)
def create_history(payload: HistoryCreate, user_id: str = Depends(current_user_id)):
    client, db = _db()
    try:
        document = payload.model_dump(exclude_none=True)
        document.update({"user_id": user_id})
        result = db.analysis_history.insert_one(document)
        return {"id": str(result.inserted_id)}
    finally: client.close()


@router.get("/{history_id}")
def get_history(history_id: str, user_id: str = Depends(current_user_id)):
    client, db = _db()
    try:
        item = db.analysis_history.find_one({"_id": ObjectId(history_id), "user_id": user_id})
        if not item: raise HTTPException(status_code=404, detail="History item not found.")
        item["id"] = str(item.pop("_id")); item.pop("user_id", None); return item
    finally: client.close()


@router.delete("/{history_id}")
def delete_history(history_id: str, user_id: str = Depends(current_user_id)):
    client, db = _db()
    try:
        result = db.analysis_history.delete_one({"_id": ObjectId(history_id), "user_id": user_id})
        if not result.deleted_count: raise HTTPException(status_code=404, detail="History item not found.")
        return {"ok": True}
    finally: client.close()


@router.delete("")
def clear_history(user_id: str = Depends(current_user_id)):
    client, db = _db()
    try: db.analysis_history.delete_many({"user_id": user_id}); return {"ok": True}
    finally: client.close()
