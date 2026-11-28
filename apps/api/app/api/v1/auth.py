from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.database.base import get_db
from app.database.models import Role, User, UserRole, UserSession
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import get_current_user, get_user_roles

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=2, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class UpdateProfileRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    retain_screenings_default: bool | None = None
    allow_research_analytics: bool | None = None


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    account_status: str
    roles: list[str]
    retain_screenings_default: bool
    allow_research_analytics: bool
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


def _serialize_user(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        account_status=user.account_status,
        roles=get_user_roles(user),
        retain_screenings_default=user.retain_screenings_default,
        allow_research_analytics=user.allow_research_analytics,
        created_at=user.created_at,
    )


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key="ns_access_token",
        value=access_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key="ns_refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 86400,
        path="/api/v1/auth",
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    email = payload.email.lower().strip()
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip(),
        account_status="active",
    )
    db.add(user)
    await db.flush()

    role_res = await db.execute(select(Role).where(Role.name == "user"))
    user_role = role_res.scalar_one_or_none()
    if user_role is None:
        user_role = Role(name="user", description="Registered user")
        db.add(user_role)
        await db.flush()
    db.add(UserRole(user_id=user.id, role_id=user_role.id))
    await db.flush()
    await db.refresh(user)

    roles = get_user_roles(user) or ["user"]
    access = create_access_token(user.id, roles)
    refresh, refresh_hash, expires_at = create_refresh_token(user.id)
    db.add(
        UserSession(
            user_id=user.id,
            refresh_token_hash=refresh_hash,
            user_agent=request.headers.get("user-agent", "")[:250],
            ip_address=request.client.host if request.client else None,
            expires_at=expires_at,
        )
    )
    await record_audit(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        actor_id=user.id,
        actor_email=user.email,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    await db.refresh(user)

    _set_auth_cookies(response, access, refresh)
    return AuthResponse(access_token=access, user=_serialize_user(user))


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    email = payload.email.lower().strip()
    res = await db.execute(select(User).where(User.email == email))
    user = res.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        await record_audit(
            db,
            action="auth.login_failed",
            resource_type="user",
            actor_email=email,
            status="FAILURE",
            ip_address=request.client.host if request.client else None,
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if user.account_status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is not active.")

    roles = get_user_roles(user) or ["user"]
    access = create_access_token(user.id, roles)
    refresh, refresh_hash, expires_at = create_refresh_token(user.id)
    db.add(
        UserSession(
            user_id=user.id,
            refresh_token_hash=refresh_hash,
            user_agent=request.headers.get("user-agent", "")[:250],
            ip_address=request.client.host if request.client else None,
            expires_at=expires_at,
        )
    )
    await record_audit(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        actor_id=user.id,
        actor_email=user.email,
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()

    _set_auth_cookies(response, access, refresh)
    return AuthResponse(access_token=access, user=_serialize_user(user))


@router.post("/logout")
async def logout(
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    ns_refresh_token: Annotated[str | None, Cookie(alias="ns_refresh_token")] = None,
):
    if ns_refresh_token:
        rhash = hash_token(ns_refresh_token)
        res = await db.execute(select(UserSession).where(UserSession.refresh_token_hash == rhash))
        sess = res.scalar_one_or_none()
        if sess:
            sess.revoked = True
            await db.commit()

    response.delete_cookie("ns_access_token", path="/")
    response.delete_cookie("ns_refresh_token", path="/api/v1/auth")
    return {"status": "logged_out"}


@router.post("/refresh", response_model=AuthResponse)
async def refresh_session(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    ns_refresh_token: Annotated[str | None, Cookie(alias="ns_refresh_token")] = None,
):
    if not ns_refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing.")
    try:
        payload = decode_token(ns_refresh_token)
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type.")
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token.")

    rhash = hash_token(ns_refresh_token)
    res = await db.execute(select(UserSession).where(UserSession.refresh_token_hash == rhash))
    sess = res.scalar_one_or_none()
    if sess is None or sess.revoked or sess.expires_at < datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or revoked.")

    user_res = await db.execute(select(User).where(User.id == sess.user_id))
    user = user_res.scalar_one_or_none()
    if user is None or user.account_status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account unavailable.")

    # Rotate refresh token
    sess.revoked = True
    roles = get_user_roles(user) or ["user"]
    access = create_access_token(user.id, roles)
    new_refresh, new_hash, expires_at = create_refresh_token(user.id)
    db.add(
        UserSession(
            user_id=user.id,
            refresh_token_hash=new_hash,
            user_agent=request.headers.get("user-agent", "")[:250],
            ip_address=request.client.host if request.client else None,
            expires_at=expires_at,
        )
    )
    await db.commit()

    _set_auth_cookies(response, access, new_refresh)
    return AuthResponse(access_token=access, user=_serialize_user(user))


@router.post("/password/reset")
async def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    # Always return generic response to prevent account enumeration
    await record_audit(
        db,
        action="auth.password_reset_requested",
        resource_type="user",
        actor_email=payload.email.lower(),
        ip_address=request.client.host if request.client else None,
    )
    await db.commit()
    return {
        "status": "accepted",
        "message": (
            "If an account matches this email, password reset instructions have been queued. "
            "In local development without SMTP configured, contact the system administrator."
        ),
    }


@router.get("/me", response_model=UserResponse)
async def get_me(user: Annotated[User, Depends(get_current_user)]):
    return _serialize_user(user)


@router.patch("/me", response_model=UserResponse)
async def update_me(
    payload: UpdateProfileRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
    if payload.retain_screenings_default is not None:
        user.retain_screenings_default = payload.retain_screenings_default
    if payload.allow_research_analytics is not None:
        user.allow_research_analytics = payload.allow_research_analytics
    await record_audit(
        db,
        action="user.profile_updated",
        resource_type="user",
        resource_id=user.id,
        actor_id=user.id,
        actor_email=user.email,
    )
    await db.commit()
    await db.refresh(user)
    return _serialize_user(user)
