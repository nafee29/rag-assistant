"""Who is asking, and what they may do.

The website handles passwords and sessions. For every request it sends this API a token that is
signed, names the person, and expires within minutes. The API trusts nothing else.
"""

import uuid
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Role, User

Db = Annotated[Session, Depends(get_db)]
Token = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


@lru_cache
def _keys() -> jwt.PyJWKClient:
    """The website publishes the public half of its signing key; this fetches and caches it."""
    return jwt.PyJWKClient(f"{get_settings().auth_url}/api/auth/jwks", timeout=10)


def _claims(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(
        token,
        _keys().get_signing_key_from_jwt(token).key,
        # Fixed here, never read from the token, so a token cannot choose a weaker check.
        algorithms=["EdDSA"],
        issuer=settings.auth_issuer,
        audience=settings.auth_audience,
        options={"require": ["exp", "sub", "iss", "aud"]},
    )


def current_user(db: Db, token: Token) -> User:
    if token is None:
        raise HTTPException(401, "Please sign in.")
    try:
        claims = _claims(token.credentials)
        user_id = uuid.UUID(claims["sub"])
        email = str(claims["email"])
    except jwt.PyJWKClientConnectionError as error:
        raise HTTPException(503, "Sign-in is not available right now.") from error
    except (jwt.PyJWTError, ValueError, KeyError) as error:
        raise HTTPException(401, "Please sign in again.") from error
    user = db.get(User, user_id)
    if user is None:
        # Nobody arrives as an admin: that takes `python -m app.make_admin`.
        role = Role.GUEST if claims.get("guest") is True else Role.MEMBER
        db.execute(insert(User).values(id=user_id, email=email, role=role).on_conflict_do_nothing())
        db.commit()
        user = db.get_one(User, user_id)
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def signed_up(user: CurrentUser) -> User:
    if user.role == Role.GUEST:
        raise HTTPException(403, "Create an account to use your own documents.")
    return user


SignedUpUser = Annotated[User, Depends(signed_up)]


def admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise HTTPException(403, "Only admins can do this.")
    return user


AdminUser = Annotated[User, Depends(admin)]
