import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.core.rate_limit import limiter
from app.core.security import (
    create_token_pair,
    decode_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models import User
from app.schemas.auth import Credentials, RefreshRequest, TokenPair, UserSummary

router = APIRouter(prefix="/auth", tags=["auth"])


def token_response(access_token: str, refresh_token: str) -> TokenPair:
    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=900,
    )


async def issue_tokens(session: AsyncSession, user: User) -> TokenPair:
    access_token, refresh_token = create_token_pair(user.id)
    user.refresh_token_hash = hash_refresh_token(refresh_token)
    await session.commit()
    return token_response(access_token, refresh_token)


@router.post("/register", response_model=TokenPair, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register(
    request: Request,
    payload: Credentials,
    session: AsyncSession = Depends(get_db),
) -> TokenPair:
    user = User(email=payload.email, password_hash=hash_password(payload.password))
    session.add(user)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="An account with that email exists.") from None
    return await issue_tokens(session, user)


@router.post("/login", response_model=TokenPair)
@limiter.limit("10/minute")
async def login(
    request: Request,
    payload: Credentials,
    session: AsyncSession = Depends(get_db),
) -> TokenPair:
    user = await session.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    return await issue_tokens(session, user)


@router.post("/refresh", response_model=TokenPair)
@limiter.limit("10/minute")
async def refresh(
    request: Request,
    payload: RefreshRequest,
    session: AsyncSession = Depends(get_db),
) -> TokenPair:
    try:
        claims = decode_token(payload.refresh_token, "refresh")
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid refresh token.") from None

    old_hash = hash_refresh_token(payload.refresh_token)
    access_token, refresh_token = create_token_pair(user_id)
    result = await session.execute(
        update(User)
        .where(User.id == user_id, User.refresh_token_hash == old_hash)
        .values(refresh_token_hash=hash_refresh_token(refresh_token))
    )
    if result.rowcount != 1:
        await session.rollback()
        raise HTTPException(status_code=401, detail="Refresh token has expired or was rotated.")
    await session.commit()
    return token_response(access_token, refresh_token)


@router.get("/me", response_model=UserSummary)
async def get_me(user: User = Depends(get_current_user)) -> UserSummary:
    return UserSummary(id=user.id, email=user.email)
