"""Auth endpoints — login, register, and current user profile."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    needs_password_rehash,
    verify_password,
)
from app.models.user import User
from app.schemas.user import Token, UserCreate, UserResponse

router = APIRouter()


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Authenticate and return a JWT access token."""
    result = await db.execute(select(User).where(User.username == form_data.username))
    user = result.scalar_one_or_none()

    if not user or not getattr(user, "is_active", True) or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if needs_password_rehash(user.hashed_password):
        user.hashed_password = hash_password(form_data.password)
        await db.commit()

    access_token = create_access_token(
        data={"sub": user.username, "role": user.role},
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )
    return Token(
        access_token=access_token,
        token_type="bearer",
        role=user.role,
        retailer_status=user.retailer_status,
        username=user.username,
        user_id=user.id,
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
):
    """Register a new customer or pending retailer applicant (privileged roles cannot be self-assigned)."""
    if payload.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator accounts cannot be self-registered",
        )
    result = await db.execute(select(User).where(User.username == payload.username))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Username already exists")

    # Retailer applicants start with customer privileges and retailer_status='pending' until Admin approval.
    assigned_role = "customer"
    retailer_status = "pending" if payload.role == "retailer" else None

    user = User(
        username=payload.username,
        hashed_password=hash_password(payload.password),
        role=assigned_role,
        retailer_status=retailer_status,
        business_name=payload.business_name.strip() if payload.business_name else None,
        business_category=payload.business_category.strip() if payload.business_category else None,
        gst_number=payload.gst_number.strip().upper() if payload.gst_number else None,
        contact_phone=payload.contact_phone.strip() if payload.contact_phone else None,
        city=payload.city.strip() if payload.city else None,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return the currently authenticated user."""
    return current_user
