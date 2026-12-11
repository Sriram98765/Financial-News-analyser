import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Cookie, HTTPException, status

JWT_ALGORITHM = "HS256"
JWT_COOKIE = "finpulse_access"


def _secret():
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if not secret or secret.startswith(("your_", "replace_me", "changeme")):
        raise RuntimeError("JWT_SECRET_KEY is not configured")
    return secret


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except (ValueError, TypeError):
        return False


def create_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": user_id, "iat": now, "exp": now + timedelta(hours=8)}, _secret(), algorithm=JWT_ALGORITHM)


def user_id_from_token(token: str | None) -> str:
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    try:
        payload = jwt.decode(token, _secret(), algorithms=[JWT_ALGORITHM])
        if not payload.get("sub"):
            raise ValueError("missing subject")
        return str(payload["sub"])
    except (jwt.InvalidTokenError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session is invalid or expired.") from exc


def current_user_id(finpulse_access: str | None = Cookie(default=None)) -> str:
    return user_id_from_token(finpulse_access)


def validate_password(password: str) -> None:
    if len(password) < 8 or not any(c.isupper() for c in password) or not any(c.islower() for c in password) or not any(c.isdigit() for c in password):
        raise HTTPException(status_code=422, detail="Password must be at least 8 characters and include upper, lower, and numeric characters.")
