"""FastAPI dependencies: the signed-in user and role checks."""

from fastapi import Depends, HTTPException, Request, status

from ..db import database as db
from .security import COOKIE_NAME, decode_token


def get_current_user(request: Request) -> dict:
    token = request.cookies.get(COOKIE_NAME)
    user_id = decode_token(token) if token else None
    user = db.get_user(user_id) if user_id is not None else None
    if user is None or not user["is_active"]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in to continue.")
    return user


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a finance admin can do this.")
    return user
