from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import auth, config, views
from .db import get_db
from .models import Notification, User

router = APIRouter()
DEMO_ACCOUNTS = {"authority": "authority.paripally@demo.test", "admin": "admin@demo.test"}


class Register(BaseModel):
    """An authority asks to join, with the location they will be in charge of."""
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=72)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Login(BaseModel):
    email: str = Field(max_length=120)
    password: str = Field(max_length=72)


@router.post("/auth/register")
def register(body: Register, request: Request, db=Depends(get_db)):
    auth.throttle(f"register:{request.client.host}", limit=20)
    email = body.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists.")
    db.add(User(name=body.name.strip(), email=email, role="authority", password_hash=auth.hash_password(body.password),
                latitude=body.latitude, longitude=body.longitude, approved=False))  # waits for an admin
    for admin in db.scalars(select(User).where(User.role == "admin", User.approved)):
        db.add(Notification(user_id=admin.id, message=f"{body.name.strip()} asks to join as an authority."))
    db.commit()
    return {"pending": True}


@router.post("/auth/login")
def login(body: Login, request: Request, response: Response, db=Depends(get_db)):
    email = body.email.strip().lower()
    auth.throttle(f"login:{request.client.host}:{email}")
    user = db.scalar(select(User).where(User.email == email, User.role.in_(auth.STAFF)))
    if not user or not auth.check_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password.")
    if not user.approved:
        raise HTTPException(403, "Your account is waiting for admin approval.")
    auth.sign_in(response, user)
    return {"user": views.user(user)}


@router.post("/auth/demo/{role}")
def demo(role: str, response: Response, db=Depends(get_db)):
    if not config.DEMO_MODE or role not in DEMO_ACCOUNTS:
        raise HTTPException(404, "Demo sign-in is not available.")
    user = db.scalar(select(User).where(User.email == DEMO_ACCOUNTS[role]))
    if not user:
        raise HTTPException(404, "Demo account missing.")
    auth.sign_in(response, user)
    return {"user": views.user(user)}


@router.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie(auth.COOKIE)
    return {"ok": True}


@router.get("/auth/me")
def me(user: User | None = Depends(auth.visitor)):
    return {"user": views.user(user) if user else None}


@router.get("/notifications")
def notifications(user: User = Depends(auth.current_user), db=Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id)
                      .order_by(Notification.id.desc()).limit(30)).all()
    return [{"id": n.id, "complaint_id": n.complaint_id, "message": n.message, "read": n.read,
             "at": views.iso(n.created_at)} for n in rows]


@router.post("/notifications/read")
def mark_read(user: User = Depends(auth.current_user), db=Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read.is_(False))):
        n.read = True
    db.commit()
    return {"ok": True}
