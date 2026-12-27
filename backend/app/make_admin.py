"""Give someone the admin role: python -m app.make_admin person@example.com

They must have signed in once. With password accounts, nobody checked that the address is theirs,
so make sure that you mean the right person. Google accounts are checked by Google.
"""

import sys

from sqlalchemy import select

from app.db import new_session
from app.models import Role, User


def make_admin(email: str) -> str:
    with new_session() as db:
        users = db.scalars(
            select(User).where(User.email == email.lower(), User.role != Role.GUEST)
        ).all()
        if len(users) != 1:
            return f"Found {len(users)} accounts for {email}. They must sign in once first."
        users[0].role = Role.ADMIN
        db.commit()
        return f"{email} is now an admin."


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(make_admin(sys.argv[1]))
