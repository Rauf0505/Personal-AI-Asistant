from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from app.core.security import create_token, get_current_user, hash_password, parse_json, verify_password
from app.db.session import get_db
from app.models.entities import OwnerSlot, TaskCategory, User
from app.schemas.api import LoginIn, RegisterIn, TokenOut, UserOut, UserUpdate
from app.services.audit import audit

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(user: User) -> dict:
    data = UserOut.model_validate(user).model_dump()
    for key in ("notification_preferences", "ai_preferences", "voice_preferences", "privacy_preferences"):
        if isinstance(data.get(key), str):
            data[key] = parse_json(data[key], {})
    return data


@router.get("/setup-status")
async def setup_status(db: AsyncSession = Depends(get_db)):
    return {"account_exists": (await db.execute(select(User.id).limit(1))).first() is not None}


@router.post("/register", response_model=TokenOut)
async def register(data: RegisterIn, db: AsyncSession = Depends(get_db)):
    if (await db.execute(select(User.id).limit(1))).first():
        raise HTTPException(409, "This personal assistant already has an account. Sign in instead.")
    db.add(OwnerSlot(id=1))
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "This personal assistant is already set up.") from exc
    user = User(
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        language=data.language,
        timezone=data.timezone,
        theme=data.theme,
    )
    db.add(user)
    await db.flush()
    for name, color in [("Work", "#9B4500"), ("Personal", "#735B38"), ("Health", "#BA1D1D")]:
        db.add(TaskCategory(user_id=user.id, name=name, color=color))
    await audit(db, "auth.register", user.id, "user", user.id)
    await db.commit()
    return {"access_token": create_token(user.id), "user": user_out(user)}


@router.post("/login", response_model=TokenOut)
async def login(data: LoginIn, db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.email == data.email.lower()))).scalar_one_or_none()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    await audit(db, "auth.login", user.id, "user", user.id)
    return {"access_token": create_token(user.id), "user": user_out(user)}


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.patch("/me", response_model=UserOut)
async def update_me(data: UserUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    for key, value in data.model_dump(exclude_none=True).items():
        setattr(user, key, value)
    await audit(db, "user.update", user.id, "user", user.id, details=list(data.model_dump(exclude_none=True).keys()))
    await db.commit()
    await db.refresh(user)
    return user_out(user)
