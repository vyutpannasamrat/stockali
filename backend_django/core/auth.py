"""JWT & RBAC compatibility layer matching STOCKALI FastAPI HS256 tokens."""
from __future__ import annotations

import base64
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
from django.conf import settings
from jose import JWTError, jwt
from rest_framework import authentication, exceptions, permissions

from core.models import Store, StoreStaff, User

_SHA256_BCRYPT_PREFIX = "$sha256-bcrypt$"


def _prehash_sha256(plain: str) -> bytes:
    return base64.b64encode(hashlib.sha256(plain.encode("utf-8")).digest())


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if hashed_password.startswith(_SHA256_BCRYPT_PREFIX):
        raw_hash = hashed_password[len(_SHA256_BCRYPT_PREFIX) :].encode("utf-8")
        return bcrypt.checkpw(_prehash_sha256(plain_password), raw_hash)
    raw_plain = plain_password.encode("utf-8")
    if len(raw_plain) > 72:
        return False
    return bcrypt.checkpw(raw_plain, hashed_password.encode("utf-8"))


def hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(_prehash_sha256(password), bcrypt.gensalt()).decode("utf-8")
    return f"{_SHA256_BCRYPT_PREFIX}{hashed}"


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update(
        {
            "exp": expire,
            "iat": now,
            "iss": settings.JWT_ISSUER,
            "aud": settings.JWT_AUDIENCE,
        }
    )
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


class StockaliJWTAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None
        token = auth_header[7:].strip()
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
                issuer=settings.JWT_ISSUER,
                audience=settings.JWT_AUDIENCE,
            )
            username = payload.get("sub")
            if not username:
                raise exceptions.AuthenticationFailed("Invalid token subject")
        except JWTError as exc:
            raise exceptions.AuthenticationFailed("Invalid or expired token") from exc

        user = User.objects.filter(username=username).first()
        if not user or not user.is_active:
            raise exceptions.AuthenticationFailed("User inactive or not found")
        return (user, payload)

    def authenticate_header(self, request):
        return "Bearer"


def require_roles(*allowed_roles: str):
    class RolePermission(permissions.BasePermission):
        def has_permission(self, request, view):
            user = request.user
            if not user or not getattr(user, "is_authenticated", False):
                return False
            if user.role in allowed_roles:
                return True
            if "staff" in allowed_roles and user.role == "customer":
                return StoreStaff.objects.filter(user_id=user.id, status="active").exists()
            return False

    return RolePermission


def get_accessible_store_ids(user: User, permission: str | None = None) -> list[uuid.UUID] | None:
    if user.role == "admin":
        return None
    owned = list(Store.objects.filter(owner_id=user.id).values_list("id", flat=True))
    staff_rows = StoreStaff.objects.filter(user_id=user.id, status="active")
    assigned: list[uuid.UUID] = []
    for st in staff_rows:
        try:
            perms = json.loads(st.permissions_json or "[]")
        except json.JSONDecodeError:
            perms = []
        if permission is None or permission in perms:
            assigned.append(st.store_id)
    return list(dict.fromkeys([*owned, *assigned]))


def has_store_access(user: User, store_id: uuid.UUID, permission: str | None = None) -> bool:
    accessible = get_accessible_store_ids(user, permission=permission)
    return accessible is None or store_id in accessible
