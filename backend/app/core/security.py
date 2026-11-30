"""Security helpers: password hashing, JWT tokens, and RBAC dependencies."""
import base64
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

_SHA256_BCRYPT_PREFIX = "$sha256-bcrypt$"


def _prehash_sha256(plain: str) -> bytes:
    """Pre-hash arbitrary-length UTF-8 passwords to 44 ASCII bytes so bcrypt never truncates."""
    return base64.b64encode(hashlib.sha256(plain.encode("utf-8")).digest())


def verify_password(plain: str, hashed: str) -> bool:
    if hashed.startswith(_SHA256_BCRYPT_PREFIX):
        raw_hash = hashed[len(_SHA256_BCRYPT_PREFIX):].encode("utf-8")
        return bcrypt.checkpw(_prehash_sha256(plain), raw_hash)
    # Legacy bcrypt compatibility (reject >72-byte passwords rather than silently truncating)
    raw_plain = plain.encode("utf-8")
    if len(raw_plain) > 72:
        return False
    return bcrypt.checkpw(raw_plain, hashed.encode("utf-8"))


def hash_password(plain: str) -> str:
    salt = bcrypt.gensalt()
    digest = _prehash_sha256(plain)
    return _SHA256_BCRYPT_PREFIX + bcrypt.hashpw(digest, salt).decode("utf-8")


def needs_password_rehash(hashed: str) -> bool:
    return not hashed.startswith(_SHA256_BCRYPT_PREFIX)


def _require_signing_key() -> str:
    key = (settings.secret_key or "").strip()
    if not key:
        raise RuntimeError("SECRET_KEY environment variable is not configured.")
    if settings.environment.lower() == "production" and key.startswith("change_this"):
        raise RuntimeError("Placeholder SECRET_KEY is not allowed in production.")
    return key


def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    now = datetime.now(timezone.utc)
    to_encode = data.copy()
    expire = now + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode.update({
        "exp": expire,
        "iat": now,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    })
    return jwt.encode(to_encode, _require_signing_key(), algorithm=settings.algorithm)


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token,
        _require_signing_key(),
        algorithms=[settings.algorithm],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
    )


async def get_current_user_optional(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
):
    """Return active User if valid Bearer token is provided, else None."""
    if not token:
        return None
    from app.models.user import User

    try:
        payload = decode_token(token)
        username: str | None = payload.get("sub")
        if not username:
            return None
    except JWTError:
        return None

    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if user is not None and not getattr(user, "is_active", True):
        return None
    return user


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
):
    """Require an authenticated User."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = await get_current_user_optional(token=token, db=db)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(*allowed_roles: str) -> Callable:
    """Dependency factory enforcing one of the specified roles."""
    async def _role_checker(current_user=Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(allowed_roles)}",
            )
        return current_user

    return _role_checker


async def get_accessible_store_ids(
    db: AsyncSession,
    user,
    permission: str | None = None,
):
    """Return None for admin (all stores) or list of store UUIDs owned/staffed by user."""
    if user.role == "admin":
        return None
    import json
    from app.models.store import Store
    from app.models.platform_v3 import StoreStaff

    owned = (await db.execute(select(Store.id).where(Store.owner_id == user.id))).scalars().all()
    staff_rows = (
        await db.execute(
            select(StoreStaff).where(StoreStaff.user_id == user.id, StoreStaff.status == "active")
        )
    ).scalars().all()
    allowed = set(owned)
    for st in staff_rows:
        perms = json.loads(st.permissions_json or "[]")
        if permission is None or permission in perms:
            allowed.add(st.store_id)
    return list(allowed)


async def require_store_access(
    db: AsyncSession,
    user,
    store_id,
    permission: str | None = None,
) -> None:
    """Enforce multi-tenant store ownership or active staff permission; raise 403 otherwise."""
    if user.role == "admin":
        return
    import json
    from app.models.store import Store
    from app.models.platform_v3 import StoreStaff

    store = (await db.execute(select(Store).where(Store.id == store_id))).scalar_one_or_none()
    if not store:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    if store.owner_id == user.id:
        return
    staff = (
        await db.execute(
            select(StoreStaff).where(
                StoreStaff.store_id == store_id,
                StoreStaff.user_id == user.id,
                StoreStaff.status == "active",
            )
        )
    ).scalar_one_or_none()
    if staff:
        perms = json.loads(staff.permissions_json or "[]")
        if permission is None or permission in perms:
            return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Not authorized for this store or missing required permission",
    )
