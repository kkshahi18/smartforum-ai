from datetime import datetime, timedelta, timezone
import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from .database import get_db, settings
from .models import User

password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)
dummy_hash = password_hash.hash("constant-time-missing-account-check")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except (UnknownHashError, ValueError):
        return False


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    error = HTTPException(
        401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"}
    )
    if credentials is None:
        raise error
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret_key,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        uid = int(payload["sub"])
        if uid <= 0:
            raise ValueError()
    except (InvalidTokenError, KeyError, ValueError, TypeError):
        raise error from None
    user = db.get(User, uid)
    if not user:
        raise error
    return user


def create_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": now,
            "exp": now + timedelta(minutes=settings.access_token_minutes),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )


def authorize_post(user: User, owner_id: int):
    if user.id != owner_id and user.role not in {"admin", "moderator"}:
        raise HTTPException(
            403, "Only the author or a moderator may change this discussion"
        )
