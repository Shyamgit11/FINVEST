from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status

from app.api.deps import DB, CurrentUser
from app.core.config import get_settings
from app.core.errors import AuthError, ForbiddenError
from app.core.rate_limit import RateLimit
from app.core.security import create_access_token
from app.models import User
from app.schemas.api import LoginRequest, PasswordChange, RegisterRequest, SessionOut, UserOut, UserUpdate
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["Accounts"])
COOKIE = "finvest_refresh"
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE)]
credentials_limit = Depends(RateLimit("auth", 10))
# Every page load refreshes once, so this allowance is wider.
refresh_limit = Depends(RateLimit("refresh", 60))


def start_session(response: Response, user: User, refresh_token: str) -> SessionOut:
    settings = get_settings()
    response.set_cookie(
        COOKIE,
        refresh_token,
        max_age=settings.refresh_token_days * 86400,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
    )
    return SessionOut(
        access_token=create_access_token(user.id),
        expires_in=settings.access_token_minutes * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[credentials_limit])
def register(body: RegisterRequest, response: Response, db: DB) -> SessionOut:
    service = AuthService(db)
    user = service.register(body.email, body.password, body.display_name)
    return start_session(response, user, service.issue_refresh_token(user.id))


@router.post("/login", dependencies=[credentials_limit])
def login(body: LoginRequest, response: Response, db: DB) -> SessionOut:
    service = AuthService(db)
    user = service.login(body.email, body.password)
    return start_session(response, user, service.issue_refresh_token(user.id))


@router.post("/demo", status_code=status.HTTP_201_CREATED, dependencies=[credentials_limit])
def demo(response: Response, db: DB) -> SessionOut:
    """Open a private guest account with sample data. It is deleted after 24 hours."""
    if not get_settings().demo_login_enabled:
        raise ForbiddenError("Guest access is turned off on this server.")
    service = AuthService(db)
    user = service.create_guest()
    return start_session(response, user, service.issue_refresh_token(user.id))


@router.post("/refresh", dependencies=[refresh_limit])
def refresh(response: Response, db: DB, token: RefreshCookie = None) -> SessionOut:
    if not token:
        raise AuthError("Sign in to continue.")
    user, new_token = AuthService(db).rotate(token)
    return start_session(response, user, new_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DB, token: RefreshCookie = None) -> None:
    AuthService(db).logout(token)
    response.delete_cookie(COOKIE, path="/api/v1/auth")


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.patch("/me")
def update_me(body: UserUpdate, user: CurrentUser, db: DB) -> UserOut:
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(user, key, value)
    db.commit()
    return UserOut.model_validate(user)


@router.post("/password", dependencies=[credentials_limit])
def change_password(body: PasswordChange, response: Response, user: CurrentUser, db: DB) -> SessionOut:
    """Changes the password and signs out every other session."""
    service = AuthService(db)
    service.change_password(user, body.current_password, body.new_password)
    return start_session(response, user, service.issue_refresh_token(user.id))


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(response: Response, user: CurrentUser, db: DB) -> None:
    AuthService(db).delete_account(user)
    response.delete_cookie(COOKIE, path="/api/v1/auth")
