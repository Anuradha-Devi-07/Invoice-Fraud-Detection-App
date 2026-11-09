"""User management (admins only)."""

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth.deps import require_admin
from ..auth.security import hash_password
from ..db import database as db
from ..models import UserCreateIn, UserUpdateIn

router = APIRouter(prefix="/api/users", tags=["users"], dependencies=[Depends(require_admin)])


@router.get("")
def list_users() -> list[dict]:
    return db.list_users()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreateIn) -> dict:
    if db.get_user_by_email(body.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    try:
        return db.create_user(body.name, body.email, hash_password(body.password), role=body.role)
    except db.DuplicateEmail:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from None


@router.patch("/{user_id}")
def update_user(user_id: int, body: UserUpdateIn, admin: dict = Depends(require_admin)) -> dict:
    target = db.get_user(user_id)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    changes = body.model_dump(exclude_none=True)
    removes_admin = target["role"] == "admin" and target["is_active"] and (
        changes.get("role") == "user" or changes.get("is_active") is False
    )
    if user_id == admin["id"] and removes_admin:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You can't remove your own admin access or deactivate yourself.")
    if removes_admin and db.count_active_admins() <= 1:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "There must be at least one active admin.")
    return db.update_user(user_id, **changes)
