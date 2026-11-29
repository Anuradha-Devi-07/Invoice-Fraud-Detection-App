"""Sign up, sign in, sign out and the current user."""

from fastapi import APIRouter, Depends, HTTPException, Response, status

from ..auth.deps import get_current_user
from ..auth.security import COOKIE_NAME, create_token, hash_password, verify_password
from ..config import settings
from ..db import database as db
from ..models import ChangePasswordIn, LoginIn, RegisterIn

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Verified against when the email is unknown, so response time doesn't reveal which emails exist.
_DUMMY_HASH = hash_password("not-a-real-password")


def _set_session(response: Response, user: dict) -> None:
    response.set_cookie(
        COOKIE_NAME,
        create_token(user["id"], user["role"]),
        max_age=settings.jwt_expire_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterIn, response: Response) -> dict:
    if db.get_user_by_email(body.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")
    try:
        user = db.create_user(body.name, body.email, hash_password(body.password), role="user")
    except db.DuplicateEmail:  # two sign-ups with the same email at once
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from None
    db.touch_last_login(user["id"])
    _set_session(response, user)
    return user


@router.post("/login")
def login(body: LoginIn, response: Response) -> dict:
    user = db.get_user_by_email(body.email)
    password_ok = verify_password(body.password, user["password_hash"] if user else _DUMMY_HASH)
    if user is None or not password_ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password.")
    if not user["is_active"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account has been deactivated. Contact your admin.")
    user.pop("password_hash")
    db.touch_last_login(user["id"])
    _set_session(response, user)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", samesite="lax", secure=settings.cookie_secure, httponly=True)


@router.get("/me")
def me(user: dict = Depends(get_current_user)) -> dict:
    return user


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: ChangePasswordIn, user: dict = Depends(get_current_user)) -> None:
    stored = db.get_user_by_email(user["email"])
    if stored is None or not verify_password(body.current_password, stored["password_hash"]):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your current password is incorrect.")
    if body.new_password == body.current_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose a new password that is different from the current one.")
    db.set_password(user["id"], hash_password(body.new_password))
