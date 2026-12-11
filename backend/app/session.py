import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.data_access import get_or_create_practice_owner, get_practice_owner_by_token
from app.db.session import get_db_session
from app.models import PracticeOwner

SESSION_COOKIE_NAME = "recruiterai_session"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 30


def issue_session_token() -> str:
    """Generate a high-entropy server-issued anonymous session token."""
    return secrets.token_urlsafe(32)


def set_session_cookie(response: Response, token: str, *, secure: bool = False) -> None:
    """Attach the anonymous practice session as an HttpOnly SameSite=Lax cookie."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )


def resolve_existing_owner(request: Request, db: Session) -> PracticeOwner | None:
    """Resolve an owner strictly from the server-issued session cookie."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    return get_practice_owner_by_token(db, session_token=token)


def require_practice_owner(
    request: Request,
    db: Annotated[Session, Depends(get_db_session)],
) -> PracticeOwner:
    """Require a valid server-issued anonymous practice session."""
    owner = resolve_existing_owner(request, db)
    if owner is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Active practice session required. Upload a resume or initialize a session.",
        )
    return owner


def get_or_issue_owner(
    request: Request,
    db: Session,
) -> tuple[PracticeOwner, str | None]:
    """Return existing session owner or create one with a newly issued token."""
    existing = resolve_existing_owner(request, db)
    if existing is not None:
        return existing, None

    new_token = issue_session_token()
    owner = get_or_create_practice_owner(db, session_token=new_token)
    return owner, new_token
