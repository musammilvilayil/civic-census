"""Actions for workers, authorities and the admin."""
from collections import Counter
from datetime import timedelta

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import auth, config, logic, views
from .db import get_db
from .models import DONE, Category, Complaint, Department, Feedback, User, now
from .routes_complaints import get_visible, save_photo

router = APIRouter()
STAFF = ("authority", "admin")


def main_complaint(db, complaint_id: int, user: User) -> Complaint:
    complaint = get_visible(db, complaint_id, user)
    if complaint.parent_id:
        raise HTTPException(409, f"This is a duplicate. Work on {complaint.parent.tracking_id} instead.")
    return complaint


class Note(BaseModel):
    remarks: str = Field("", max_length=300)


@router.post("/complaints/{complaint_id}/start")
def start(complaint_id: int, body: Note, user: User = Depends(auth.require("worker")), db=Depends(get_db)):
    complaint = main_complaint(db, complaint_id, user)
    if complaint.status != "Assigned":
        raise HTTPException(409, "Only a newly assigned task can be started.")
    logic.set_status(db, complaint, "In Progress", user, body.remarks or "Work started")
    db.commit()
    return views.detail(db, complaint, user)


@router.post("/complaints/{complaint_id}/decline")
def decline(complaint_id: int, body: Note, user: User = Depends(auth.require("worker")), db=Depends(get_db)):
    """Worker is busy: pass the task to someone else."""
    complaint = main_complaint(db, complaint_id, user)
    if complaint.status != "Assigned":
        raise HTTPException(409, "Only a task you have not started can be passed on.")
    logic.set_status(db, complaint, "Submitted", user,
                     f"Passed on: {body.remarks or 'worker busy'}", tell_citizen=False)
    logic.auto_assign(db, complaint, exclude={user.id})
    db.commit()
    return {"ok": True}


@router.post("/complaints/{complaint_id}/resolve")
def resolve(complaint_id: int, photo: UploadFile = File(...), remarks: str = Form("", max_length=300),
            user: User = Depends(auth.require("worker")), db=Depends(get_db)):
    complaint = main_complaint(db, complaint_id, user)
    if complaint.status != "In Progress":
        raise HTTPException(409, "Start the work before marking it resolved.")
    complaint.proof_image = save_photo(photo)
    logic.set_status(db, complaint, "Resolved", user, remarks or "Work completed")
    db.commit()
    return views.detail(db, complaint, user)


class Assign(BaseModel):
    worker_id: int | None = None  # empty = pick automatically
    remarks: str = Field("", max_length=300)


@router.post("/complaints/{complaint_id}/assign")
def assign(complaint_id: int, body: Assign, user: User = Depends(auth.require(*STAFF)), db=Depends(get_db)):
    complaint = main_complaint(db, complaint_id, user)
    if complaint.status in DONE:
        raise HTTPException(409, "This complaint is already finished.")
    complaint.escalated = False
    if body.worker_id:
        worker = db.get(User, body.worker_id)
        if not worker or worker.role != "worker" or not worker.approved \
                or worker.department_id != complaint.department_id:
            raise HTTPException(422, "Choose a worker from this department.")
        logic.assign(db, complaint, worker, user, body.remarks or f"Assigned to {worker.name}")
    elif not logic.auto_assign(db, complaint, by=user):
        db.commit()
        raise HTTPException(409, "No worker in this department is available.")
    db.commit()
    return views.detail(db, complaint, user)


class StatusChange(BaseModel):
    status: str = Field(pattern="^(Under Review|In Progress|Resolved|Closed|Rejected)$")
    remarks: str = Field("", max_length=300)


@router.post("/complaints/{complaint_id}/status")
def change_status(complaint_id: int, body: StatusChange,
                  user: User = Depends(auth.require(*STAFF)), db=Depends(get_db)):
    complaint = main_complaint(db, complaint_id, user)
    if body.status == "Rejected" and not body.remarks.strip():
        raise HTTPException(422, "Give a reason for rejecting.")
    logic.set_status(db, complaint, body.status, user, body.remarks)
    db.commit()
    return views.detail(db, complaint, user)


class Review(BaseModel):
    category_id: int


@router.post("/complaints/{complaint_id}/review")
def review(complaint_id: int, body: Review, user: User = Depends(auth.require(*STAFF)), db=Depends(get_db)):
    """A person confirms or corrects the category, then the task is assigned."""
    complaint = main_complaint(db, complaint_id, user)
    category = db.get(Category, body.category_id)
    if not category:
        raise HTTPException(422, "Choose a category.")
    if complaint.status in DONE:
        raise HTTPException(409, "This complaint is already finished.")
    complaint.category_id, complaint.category = category.id, category
    complaint.department_id, complaint.department = category.department_id, category.department
    complaint.review_reason = None
    logic.score(db, complaint, category)
    logic.auto_assign(db, complaint, by=user)
    db.commit()
    return {"ok": True}


@router.get("/workers")
def workers(department_id: int | None = None, user: User = Depends(auth.require(*STAFF)), db=Depends(get_db)):
    if user.role == "authority":
        department_id = user.department_id
    query = select(User).where(User.role == "worker", User.approved)
    if department_id:
        query = query.where(User.department_id == department_id)
    load = Counter(db.scalars(select(Complaint.assigned_to).where(
        Complaint.status.not_in(DONE), Complaint.parent_id.is_(None))))
    return [{**views.user(w), "open_tasks": load.get(w.id, 0)} for w in db.scalars(query.order_by(User.name))]


@router.get("/stats")
def stats(user: User = Depends(auth.require(*STAFF)), db=Depends(get_db)):
    query = select(Complaint)
    if user.role == "authority":
        query = query.where(Complaint.department_id == user.department_id)
    every = db.scalars(query).all()
    rows = [c for c in every if not c.parent_id]
    open_rows = [c for c in rows if c.status not in DONE]
    finished = [c for c in rows if c.resolved_at]
    ratings = db.scalars(select(Feedback.rating).where(
        Feedback.complaint_id.in_([c.id for c in every]))).all()
    today = now().date()
    daily = Counter(c.created_at.date() for c in every)
    return {
        "total": len(rows), "open": len(open_rows),
        "high_open": sum(c.priority == "High" for c in open_rows),
        "escalated": sum(c.escalated for c in open_rows),
        "review": sum(c.status == "Under Review" for c in open_rows),
        "resolved": len(finished), "duplicates": len(every) - len(rows),
        "average_hours": round(sum((c.resolved_at - c.created_at).total_seconds() for c in finished)
                               / len(finished) / 3600, 1) if finished else None,
        "rating": round(sum(ratings) / len(ratings), 1) if ratings else None,
        "by_category": Counter(c.category.name for c in rows).most_common(),
        "by_status": Counter(c.status for c in rows).most_common(),
        "by_zone": Counter(c.zone.name for c in rows if c.zone).most_common(),
        "daily": [{"date": str(today - timedelta(days=i)), "count": daily.get(today - timedelta(days=i), 0)}
                  for i in range(13, -1, -1)],
    }


@router.get("/users")
def users(user: User = Depends(auth.require("admin")), db=Depends(get_db)):
    return [views.user(u) for u in db.scalars(select(User).order_by(User.approved, User.role, User.name))]


class UserChange(BaseModel):
    approved: bool


@router.post("/users/{user_id}")
def change_user(user_id: int, body: UserChange, admin: User = Depends(auth.require("admin")), db=Depends(get_db)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "User not found.")
    if target.id == admin.id:
        raise HTTPException(409, "You cannot disable your own account.")
    target.approved = body.approved
    if not body.approved:  # hand their unfinished work to someone else
        for complaint in db.scalars(select(Complaint).where(
                Complaint.assigned_to == target.id, Complaint.status.not_in(DONE))).all():
            logic.auto_assign(db, complaint, exclude={target.id}, by=admin)
    db.commit()
    return views.user(target)


class NewCategory(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    department_id: int
    base_severity: int = Field(45, ge=0, le=100)


@router.post("/categories")
def add_category(body: NewCategory, user: User = Depends(auth.require("admin")), db=Depends(get_db)):
    if not db.get(Department, body.department_id):
        raise HTTPException(422, "Choose a department.")
    key = "_".join(body.name.lower().split())[:40]
    if db.scalar(select(Category).where(Category.key == key)):
        raise HTTPException(409, "That category already exists.")
    db.add(Category(key=key, name=body.name.strip(), department_id=body.department_id,
                    base_severity=body.base_severity))
    db.commit()
    return {"ok": True}


@router.post("/categories/{category_id}/toggle")
def toggle_category(category_id: int, user: User = Depends(auth.require("admin")), db=Depends(get_db)):
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(404, "Category not found.")
    category.active = not category.active
    db.commit()
    return {"active": category.active}


@router.get("/categories")
def all_categories(user: User = Depends(auth.require("admin")), db=Depends(get_db)):
    return [{"id": c.id, "name": c.name, "department": c.department.name,
             "base_severity": c.base_severity, "active": c.active}
            for c in db.scalars(select(Category).order_by(Category.id))]


@router.post("/complaints/{complaint_id}/expire")
def expire(complaint_id: int, user: User = Depends(auth.require("admin")), db=Depends(get_db)):
    """Demo tool: make the deadline pass now so escalation can be shown."""
    if not config.DEMO_MODE:
        raise HTTPException(404, "Only available in demo mode.")
    complaint = main_complaint(db, complaint_id, user)
    if complaint.status in DONE:
        raise HTTPException(409, "This complaint is already finished.")
    complaint.due_at = now() - timedelta(minutes=1)
    complaint.escalated = False
    db.commit()
    logic.escalate_overdue(db)
    return views.detail(db, complaint, user)
