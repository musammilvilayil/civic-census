"""Turn database rows into the JSON the frontend reads."""
from sqlalchemy import select

from .models import Complaint, ComplaintUpdate, Feedback, User


def iso(value):
    return value.isoformat() + "Z" if value else None


def user(u: User) -> dict:
    return {
        "id": u.id, "name": u.name, "email": u.email, "role": u.role, "approved": u.approved,
        "available": u.available,
        "department": u.department.name if u.department else None, "department_id": u.department_id,
        "zone": u.zone.name if u.zone else None, "zone_id": u.zone_id,
    }


def complaint(c: Complaint) -> dict:
    return {
        "id": c.id, "tracking_id": c.tracking_id,
        "category": c.category.name, "category_key": c.category.key, "category_id": c.category_id,
        "description": c.description, "address": c.address,
        "latitude": c.latitude, "longitude": c.longitude, "hazards": c.hazards or [],
        "status": c.status, "priority": c.priority, "priority_score": c.priority_score,
        "severity": c.severity, "department": c.department.name,
        "zone": c.zone.name if c.zone else None,
        "worker": c.worker.name if c.worker else None, "assigned_to": c.assigned_to,
        "escalated": c.escalated, "report_count": c.report_count,
        "review_reason": c.review_reason,
        "image": f"/api/complaints/{c.id}/image" if c.image else None,
        "proof_image": f"/api/complaints/{c.id}/proof" if c.proof_image else None,
        "created_at": iso(c.created_at), "due_at": iso(c.due_at), "resolved_at": iso(c.resolved_at),
    }


def detail(db, c: Complaint, viewer: User) -> dict:
    main = c.parent or c
    history = db.scalars(select(ComplaintUpdate).where(ComplaintUpdate.complaint_id == main.id)
                         .order_by(ComplaintUpdate.id)).all()
    rating = db.scalar(select(Feedback).where(Feedback.complaint_id == c.id))
    data = complaint(c)
    if c.parent:  # a duplicate follows the original's progress
        for key in ("status", "priority", "priority_score", "worker", "assigned_to", "escalated",
                    "report_count", "due_at", "resolved_at"):
            data[key] = complaint(main)[key]
        data["duplicate_of"] = main.tracking_id
        if main.proof_image:
            data["proof_image"] = f"/api/complaints/{c.id}/proof"
    data.update({
        "detected_issue": c.detected_issue, "confidence": c.confidence, "boxes": c.boxes or [],
        "factors": main.factors or {},
        "history": [{
            "status": h.status, "remarks": h.remarks, "at": iso(h.updated_at),
            "by": "System" if not h.user else (h.user.name if viewer.role != "citizen" else h.user.role.title()),
        } for h in history],
        "feedback": {"rating": rating.rating, "comment": rating.comment} if rating else None,
        "mine": c.user_id == viewer.id,
    })
    if viewer.role in ("authority", "admin"):
        data["reporter"] = {"name": c.reporter.name, "email": c.reporter.email}
    return data
