"""Who is asking. For now everyone is one local user; real login arrives in milestone 5.

Every document already has an owner and every query already takes a user, so adding login
means changing this file, not the rest of the app.
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import User

LOCAL_EMAIL = "local@example.com"

Db = Annotated[Session, Depends(get_db)]


def check_environment() -> None:
    if get_settings().app_env != "development":
        raise RuntimeError("Login is not built yet, so this app must not be put online.")


def current_user(db: Db) -> User:
    user = db.scalar(select(User).where(User.email == LOCAL_EMAIL))
    if user is None:
        db.execute(insert(User).values(email=LOCAL_EMAIL, role="admin").on_conflict_do_nothing())
        db.commit()
        user = db.scalars(select(User).where(User.email == LOCAL_EMAIL)).one()
    return user


CurrentUser = Annotated[User, Depends(current_user)]
