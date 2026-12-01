from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import security
from app.config import get_settings
from app.db import get_db
from app.errors import ApiError, error_responses
from app.models import User
from app.ratelimit import login_limiter, signup_limiter
from app.schemas import AccountDeleteInput, Credentials, SessionOut, SignUp, UserOut
from app.security import Csrf, SessionAndUser, StudentUser

router = APIRouter(prefix="/auth", tags=["auth"])

TAKEN = "An account with this email already exists. Sign in instead."


@router.post(
    "/login",
    response_model=SessionOut,
    responses=error_responses(401, 403, 422, 429),
    summary="Sign in",
)
def login(
    body: Credentials,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> SessionOut:
    email = body.email.lower()
    client_ip = request.client.host if request.client else "unknown"
    key = f"{client_ip}:{email}"
    if not login_limiter.hit(key):
        raise ApiError("rate_limited", "Too many sign-in attempts. Try again in a few minutes.")
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    ok = security.verify_password(body.password, user.password_hash if user else None)
    if user is None or not ok:
        raise ApiError("invalid_credentials", "Email or password is incorrect.")
    if not user.enabled:
        raise ApiError("account_disabled", "This account is disabled.")
    login_limiter.reset(key)
    sess = security.start_session(db, response, user)
    return SessionOut(user=UserOut.model_validate(user), csrf_token=sess.csrf_token)


@router.post(
    "/register",
    response_model=SessionOut,
    status_code=201,
    responses=error_responses(400, 403, 409, 429),
    summary="Create a student account and sign in",
)
def register(
    body: SignUp,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> SessionOut:
    if not get_settings().allow_signup:
        raise ApiError("forbidden", "Sign up is closed. Ask an administrator for an account.")
    client_ip = request.client.host if request.client else "unknown"
    if not signup_limiter.hit(client_ip):
        raise ApiError("rate_limited", "Too many new accounts from this device. Try again later.")
    email = body.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise ApiError("conflict", TAKEN)
    # Role is never taken from the request: public accounts are always students.
    user = User(email=email, password_hash=security.hash_password(body.password), role="student")
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ApiError("conflict", TAKEN) from None
    sess = security.start_session(db, response, user)
    response.headers["Location"] = str(request.url_for("me"))
    return SessionOut(user=UserOut.model_validate(user), csrf_token=sess.csrf_token)


@router.get(
    "/me",
    response_model=SessionOut,
    responses=error_responses(401, 403),
    summary="Read the current account and session verification token",
)
def me(su: SessionAndUser) -> SessionOut:
    sess, user = su
    return SessionOut(user=UserOut.model_validate(user), csrf_token=sess.csrf_token)


@router.post(
    "/logout",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403),
    summary="End the current session",
)
def logout(su: SessionAndUser, response: Response, db: Annotated[Session, Depends(get_db)]) -> None:
    security.end_session(db, response, su[0])


@router.post(
    "/me/delete",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403),
    summary="Permanently delete the signed-in student account",
)
def delete_my_account(
    body: AccountDeleteInput,
    user: StudentUser,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    if not security.verify_password(body.password, user.password_hash):
        raise ApiError("invalid_credentials", "Password is incorrect.")
    db.delete(user)
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(security.COOKIE_NAME, path="/")
    return response
