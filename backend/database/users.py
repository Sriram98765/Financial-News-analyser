import os
from datetime import datetime, timezone

from backend.database.mongo import mongo_settings_from_env


def user_database():
    settings = mongo_settings_from_env()
    if not settings:
        return None
    from pymongo import MongoClient
    client = MongoClient(settings["uri"], serverSelectionTimeoutMS=2500, connectTimeoutMS=2500)
    client.admin.command("ping")
    db = client[settings["database"]]
    db.users.create_index("email", unique=True)
    db.analysis_history.create_index([("user_id", 1), ("created_at", -1)])
    db.chat_conversations.create_index([("user_id", 1), ("updated_at", -1)])
    return client, db


def unavailable():
    from fastapi import HTTPException
    raise HTTPException(status_code=503, detail="User persistence is not configured. Set MONGODB_URI to enable accounts.")


def public_user(document):
    return {"id": str(document["_id"]), "full_name": document["full_name"], "email": document["email"], "created_at": document["created_at"]}


def save_history(user_id, payload):
    result = user_database()
    if not result:
        return
    client, db = result
    try:
        db.analysis_history.insert_one({**payload, "user_id": user_id, "created_at": datetime.now(timezone.utc)})
    finally:
        client.close()
