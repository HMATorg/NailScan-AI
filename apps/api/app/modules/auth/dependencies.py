from __future__ import annotations

from typing import Annotated

import jwt
from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token, hash_token
from app.database.base import get_db
from app.database.models import User


def get_user_roles(user: User) -> list[str]:
    return [ur.role.name for ur in user.roles if ur.role is not None]


async def get_current_user_optional(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
    access_token: Annotated[str | None, Cookie(alias="ns_access_token")] = None,
) -> User | None:
    token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    elif access_token:
        token = access_token

    if not token:
        return None

    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            return None
        user_id = payload.get("sub")
        if not user_id:
            return None
    except jwt.PyJWTError:
        return None

    res = await db.execute(select(User).where(User.id == user_id))
    user = res.scalar_one_or_none()
    if user is None or user.account_status != "active":
        return None
    return user


async def get_current_user(
    user: Annotated[User | None, Depends(get_current_user_optional)],
) -> User:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return user


def require_roles(*allowed_roles: str):
    async def _checker(user: Annotated[User, Depends(get_current_user)]) -> User:
        roles = set(get_user_roles(user))
        if not roles.intersection(allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this resource.",
            )
        return user

    return _checker


def get_guest_token_hash(
    x_guest_token: Annotated[str | None, Header(alias="X-Guest-Token")] = None,
    ns_guest_token: Annotated[str | None, Cookie(alias="ns_guest_token")] = None,
) -> str | None:
    raw = x_guest_token or ns_guest_token
    if not raw or len(raw) < 8:
        return None
    return hash_token(raw)
