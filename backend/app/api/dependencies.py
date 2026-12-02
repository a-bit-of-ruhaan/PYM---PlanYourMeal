from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.db.session import SessionLocal
from app.models import AiRequestLog, User

bearer_scheme = HTTPBearer(auto_error=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    try:
        claims = decode_token(credentials.credentials, "access")
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise unauthorized from None
    user = await session.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


def authenticated_rate_key(request: Request) -> str:
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() == "bearer" and token:
        try:
            claims = decode_token(token, "access")
            return f"user:{claims['sub']}"
        except (jwt.InvalidTokenError, KeyError, TypeError):
            pass
    return f"ip:{request.client.host if request.client else 'unknown'}"


async def enforce_ai_quota(
    session: AsyncSession,
    user_id: int,
    route: str,
) -> None:
    user = await session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")

    now = datetime.now(timezone.utc)
    minute_start = now - timedelta(minutes=1)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    minute_count, day_count = (
        await session.execute(
            select(
                func.count(AiRequestLog.id).filter(AiRequestLog.created_at >= minute_start),
                func.count(AiRequestLog.id).filter(AiRequestLog.created_at >= day_start),
            ).where(AiRequestLog.user_id == user_id)
        )
    ).one()
    if minute_count >= 5:
        raise HTTPException(
            status_code=429,
            detail="AI request limit reached. Try again in a minute.",
        )
    if day_count >= 30:
        raise HTTPException(
            status_code=429,
            detail="Daily AI request limit reached. Try again tomorrow.",
        )

    session.add(AiRequestLog(user_id=user_id, route=route))
    await session.commit()
