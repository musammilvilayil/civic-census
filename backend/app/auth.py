import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response

from . import config
from .db import get_db
from .models import User

COOKIE = "civic_staff"  # an authority or admin, after signing in
GUEST = "civic_guest"   # a normal user's browser: they never sign in, but can follow their own reports
STAFF = ("authority", "admin")
_attempts: dict[str, deque] = defaultdict(deque)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def check_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode()[:72], hashed.encode())


def throttle(key: str, limit: int = 10, window: int = 300) -> None:
    seen, cutoff = _attempts[key], time.monotonic() - window
    while seen and seen[0] < cutoff:
        seen.popleft()
    if len(seen) >= limit:
        raise HTTPException(429, "Too many attempts. Try again in a few minutes.")
    seen.append(time.monotonic())


def _remember(response: Response, cookie: str, user: User, days: int) -> None:
    token = jwt.encode({"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(days=days)},
                       config.SECRET, algorithm="HS256")
    # HttpOnly cookie so <img> tags can load protected photos; Lax blocks cross-site POSTs.
    response.set_cookie(cookie, token, httponly=True, samesite="lax", max_age=days * 86400)


def sign_in(response: Response, user: User) -> None:
    _remember(response, COOKIE, user, days=7)


def new_guest(response: Response, db) -> User:
    """A normal user's first report: no name, email or password, only a cookie in their browser."""
    user = User(name="Normal user", email=f"guest-{secrets.token_hex(8)}", password_hash="", role="citizen")
    db.add(user)
    db.flush()
    _remember(response, GUEST, user, days=365)
    return user


def _from_cookie(request: Request, cookie: str, db) -> User | None:
    try:
        payload = jwt.decode(request.cookies.get(cookie, ""), config.SECRET, algorithms=["HS256"])
        return db.get(User, int(payload["sub"]))
    except jwt.PyJWTError:
        return None


def visitor(request: Request, db=Depends(get_db)) -> User | None:
    """Signed-in staff, else the normal user this browser belongs to, else None (nothing reported yet)."""
    staff = _from_cookie(request, COOKIE, db)
    if staff and staff.role in STAFF and staff.approved:
        return staff
    guest = _from_cookie(request, GUEST, db)
    return guest if guest and guest.role == "citizen" else None


def current_user(user: User | None = Depends(visitor)) -> User:
    if user is None:
        raise HTTPException(401, "Please sign in.")
    return user


def require(*roles: str):
    def check(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Your account cannot do this.")
        return user
    return check
