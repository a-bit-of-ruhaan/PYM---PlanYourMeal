import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

PASSWORD_HASHER = PasswordHash.recommended()
ALGORITHM = "HS256"
ACCESS_TOKEN_SECONDS = 15 * 60
REFRESH_TOKEN_DAYS = 30


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return PASSWORD_HASHER.verify(password, password_hash)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_token_pair(user_id: int) -> tuple[str, str]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    secret = settings.jwt_secret_key.get_secret_value()
    access_token = jwt.encode(
        {
            "sub": str(user_id),
            "typ": "access",
            "iat": now,
            "exp": now + timedelta(seconds=ACCESS_TOKEN_SECONDS),
            "jti": secrets.token_urlsafe(16),
        },
        secret,
        algorithm=ALGORITHM,
    )
    refresh_token = jwt.encode(
        {
            "sub": str(user_id),
            "typ": "refresh",
            "iat": now,
            "exp": now + timedelta(days=REFRESH_TOKEN_DAYS),
            "jti": secrets.token_urlsafe(32),
        },
        secret,
        algorithm=ALGORITHM,
    )
    return access_token, refresh_token


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    claims = jwt.decode(
        token,
        get_settings().jwt_secret_key.get_secret_value(),
        algorithms=[ALGORITHM],
        options={"require": ["sub", "typ", "exp", "iat", "jti"]},
    )
    if claims.get("typ") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type.")
    return claims
