from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, EmailStr, Field

from backend.auth import JWT_COOKIE, create_token, current_user_id, hash_password, validate_password, verify_password
from backend.database.users import public_user, unavailable, user_database

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str
    confirm_password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


def _cookie(response: Response, token: str):
    response.set_cookie(JWT_COOKIE, token, httponly=True, secure=False, samesite="lax", max_age=8 * 3600)
    import secrets
    response.set_cookie("finpulse_csrf", secrets.token_urlsafe(32), httponly=False, secure=False, samesite="lax", max_age=8 * 3600)


@router.post("/register", status_code=201)
def register(request: RegisterRequest, response: Response):
    if request.password != request.confirm_password:
        raise HTTPException(status_code=422, detail="Passwords do not match.")
    validate_password(request.password)
    result = user_database()
    if not result:
        unavailable()
    client, db = result
    try:
        email = request.email.lower()
        if db.users.find_one({"email": email}):
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        now = datetime.now(timezone.utc)
        created = db.users.insert_one({"full_name": request.full_name.strip(), "email": email, "password_hash": hash_password(request.password), "created_at": now, "updated_at": now})
        user = db.users.find_one({"_id": created.inserted_id})
        _cookie(response, create_token(str(created.inserted_id)))
        return {"user": public_user(user)}
    finally:
        client.close()


@router.post("/login")
def login(request: LoginRequest, response: Response):
    result = user_database()
    if not result:
        unavailable()
    client, db = result
    try:
        user = db.users.find_one({"email": request.email.lower()})
        if not user or not verify_password(request.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        _cookie(response, create_token(str(user["_id"])))
        return {"user": public_user(user)}
    finally:
        client.close()


@router.get("/me")
def me(user_id: str = Depends(current_user_id)):
    result = user_database()
    if not result:
        unavailable()
    client, db = result
    try:
        user = db.users.find_one({"_id": ObjectId(user_id)})
        if not user:
            raise HTTPException(status_code=401, detail="Account not found.")
        return {"user": public_user(user)}
    finally:
        client.close()


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(JWT_COOKIE)
    response.delete_cookie("finpulse_csrf")
    return {"ok": True}
