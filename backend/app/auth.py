import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response

from . import config
from .db import get_db
from .models import User

COOKIE = "civic_session"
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


def sign_in(response: Response, user: User) -> None:
    token = jwt.encode({"sub": str(user.id), "exp": datetime.now(timezone.utc) + timedelta(days=7)},
                       config.SECRET, algorithm="HS256")
    # HttpOnly cookie so <img> tags can load protected photos; Lax blocks cross-site POSTs.
    response.set_cookie(COOKIE, token, httponly=True, samesite="lax", max_age=7 * 86400)


def current_user(request: Request, db=Depends(get_db)) -> User:
    try:
        payload = jwt.decode(request.cookies.get(COOKIE, ""), config.SECRET, algorithms=["HS256"])
        user = db.get(User, int(payload["sub"]))
    except jwt.PyJWTError:
        user = None
    if user is None or not user.approved:
        raise HTTPException(401, "Please sign in.")
    return user


def require(*roles: str):
    def check(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Your account cannot do this.")
        return user
    return check
