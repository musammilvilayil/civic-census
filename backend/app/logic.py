"""Civic rules: severity, priority, duplicates, assignment, escalation, notifications."""
import logging
import math
import smtplib
import threading
from datetime import timedelta
from email.message import EmailMessage

from sqlalchemy import func, select

from . import ai, config
from .models import (DONE, Category, Complaint, ComplaintUpdate, CriticalSite, Notification,
                     User, Zone, now)

log = logging.getLogger("civic")

HAZARDS = {  # ticked by the citizen -> location criticality points
    "electric_line": 100,
    "hospital": 80,
    "school": 80,
    "water_flow": 70,
    "main_road": 60,
}
SITE_RADIUS_M = 150


def distance_m(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 12_742_000 * math.asin(math.sqrt(a))


def label(score: int, high: int, medium: int) -> str:
    return "High" if score >= high else "Medium" if score >= medium else "Low"


def location_criticality(db, complaint: Complaint) -> tuple[int, list[str]]:
    points, reasons = [], []
    for hazard in complaint.hazards or []:
        if hazard in HAZARDS:
            points.append(HAZARDS[hazard])
            reasons.append(hazard.replace("_", " "))
    for site in db.scalars(select(CriticalSite)):
        if distance_m(complaint.latitude, complaint.longitude, site.latitude, site.longitude) <= SITE_RADIUS_M:
            points.append(HAZARDS.get(site.kind, 50))
            reasons.append(site.name)
    if not points:
        return 0, []
    # strongest factor, plus a little for every additional one
    return min(100, max(points) + 10 * (len(points) - 1)), reasons


def score(db, complaint: Complaint, category: Category) -> None:
    """Fill severity and priority. Confidence is never used as severity."""
    same = [b for b in complaint.boxes or [] if b["issue"] == category.key]
    area = max(((b["box"][2] - b["box"][0]) * (b["box"][3] - b["box"][1]) for b in same), default=0.0)
    severity = min(100, category.base_severity + round(min(area, 0.5) * 50))
    location, reasons = location_criticality(db, complaint)
    reports = min(complaint.report_count - 1, 5) / 5 * 100
    confidence = (complaint.confidence or 0) * 100 if complaint.detected_issue == category.key else 0

    priority = round(0.40 * severity + 0.25 * location + 0.20 * reports + 0.15 * confidence)
    # Floors: a dangerous issue must not rank low just because it was reported once.
    if "electric_line" in (complaint.hazards or []):
        priority = max(priority, 80)  # a possible live wire is always urgent
    elif severity >= 80:
        priority = max(priority, 70)  # e.g. an open manhole
    elif severity >= 60:
        priority = max(priority, 40)

    complaint.severity_score = severity
    complaint.severity = label(severity, 70, 45)
    complaint.priority_score = priority
    complaint.priority = label(priority, 65, 35)
    complaint.factors = {
        "severity": severity, "location": location, "reports": round(reports),
        "confidence": round(confidence), "near": reasons,
    }


def find_duplicate(db, complaint: Complaint) -> Complaint | None:
    query = select(Complaint).where(
        Complaint.category_id == complaint.category_id,
        Complaint.parent_id.is_(None),
        Complaint.status.not_in(DONE),
    )
    best, best_rank = None, None
    for other in db.scalars(query):
        if other.id == complaint.id:
            continue
        metres = distance_m(complaint.latitude, complaint.longitude, other.latitude, other.longitude)
        if metres > config.DUPLICATE_RADIUS_M:
            continue
        alike = ai.similarity(complaint.embedding, other.embedding)
        looks_same = alike is not None and alike >= config.DUPLICATE_SIMILARITY
        if not (looks_same or metres <= config.DUPLICATE_SAME_SPOT_M):
            continue
        rank = (-(alike or 0), metres)
        if best_rank is None or rank < best_rank:
            best, best_rank = other, rank
    return best


def nearest_zone(db, latitude: float, longitude: float) -> Zone | None:
    zones = db.scalars(select(Zone)).all()
    return min(zones, key=lambda z: distance_m(latitude, longitude, z.latitude, z.longitude), default=None)


# ---------------------------------------------------------------- notifications

def _send_email(address: str, subject: str, body: str) -> None:
    try:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = config.SMTP_FROM, address, subject
        message.set_content(body)
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as smtp:
            smtp.starttls()
            if config.SMTP_USER:
                smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
            smtp.send_message(message)
    except Exception:
        log.exception("email to %s failed", address)


def notify(db, user: User | None, complaint: Complaint, message: str) -> None:
    if user is None:
        return
    db.add(Notification(user_id=user.id, complaint_id=complaint.id, message=message[:300]))
    if config.SMTP_HOST:
        threading.Thread(target=_send_email, daemon=True,
                         args=(user.email, f"{complaint.tracking_id}: update", message)).start()


def reporters(db, complaint: Complaint) -> list[User]:
    """Everyone who reported this issue, duplicates included."""
    ids = {complaint.user_id}
    ids.update(db.scalars(select(Complaint.user_id).where(Complaint.parent_id == complaint.id)))
    return list(db.scalars(select(User).where(User.id.in_(ids))))


def officers(db, department_id: int) -> list[User]:
    return list(db.scalars(select(User).where(
        User.approved,
        (User.role == "admin") | ((User.role == "authority") & (User.department_id == department_id)),
    )))


def set_status(db, complaint: Complaint, status: str, by: User | None, remarks: str = "",
               tell_citizen: bool = True) -> None:
    complaint.status = status
    complaint.resolved_at = (complaint.resolved_at or now()) if status in ("Resolved", "Closed") else None
    db.add(ComplaintUpdate(complaint_id=complaint.id, updated_by=by.id if by else None,
                           status=status, remarks=remarks[:300]))
    for child in db.scalars(select(Complaint).where(Complaint.parent_id == complaint.id)):
        child.status, child.resolved_at = status, complaint.resolved_at
    if tell_citizen:
        for user in reporters(db, complaint):
            notify(db, user, complaint, f"{complaint.category.name} ({complaint.tracking_id}) is now {status}.")


# ---------------------------------------------------------------- assignment

def pick_worker(db, complaint: Complaint, exclude: set[int] = frozenset()) -> User | None:
    """Same department, available; own zone first, then fewest open tasks."""
    workers = [w for w in db.scalars(select(User).where(
        User.role == "worker", User.approved, User.available,
        User.department_id == complaint.department_id,
    )) if w.id not in exclude]
    if not workers:
        return None
    load = dict(db.execute(
        select(Complaint.assigned_to, func.count()).where(
            Complaint.status.not_in(DONE), Complaint.parent_id.is_(None),
        ).group_by(Complaint.assigned_to)
    ).all())
    return min(workers, key=lambda w: (w.zone_id != complaint.zone_id, load.get(w.id, 0), w.id))


def assign(db, complaint: Complaint, worker: User, by: User | None, remarks: str = "") -> None:
    complaint.assigned_to, complaint.worker = worker.id, worker
    complaint.due_at = now() + timedelta(hours=config.SLA_HOURS[complaint.priority])
    complaint.review_reason = None
    set_status(db, complaint, "Assigned", by, remarks or f"Assigned to {worker.name}")
    notify(db, worker, complaint,
           f"New {complaint.priority.lower()} priority task: {complaint.category.name} ({complaint.tracking_id}).")


def auto_assign(db, complaint: Complaint, exclude: set[int] = frozenset(), by: User | None = None) -> bool:
    worker = pick_worker(db, complaint, exclude)
    if worker is None:
        complaint.assigned_to, complaint.worker = None, None
        complaint.due_at = now() + timedelta(hours=config.SLA_HOURS[complaint.priority])
        for officer in officers(db, complaint.department_id):
            notify(db, officer, complaint,
                   f"No worker is free for {complaint.tracking_id}. Assign it manually.")
        return False
    assign(db, complaint, worker, by, f"Auto-assigned to {worker.name}")
    return True


def escalate_overdue(db) -> int:
    """Run periodically: anything past its deadline is escalated, and moved on if never started."""
    overdue = db.scalars(select(Complaint).where(
        Complaint.status.not_in(DONE), Complaint.parent_id.is_(None),
        Complaint.escalated.is_(False), Complaint.due_at < now(),
    )).all()
    for complaint in overdue:
        complaint.escalated = True
        db.add(ComplaintUpdate(complaint_id=complaint.id, status=complaint.status,
                               remarks="Escalated: deadline passed"))
        for officer in officers(db, complaint.department_id):
            notify(db, officer, complaint,
                   f"Overdue: {complaint.category.name} ({complaint.tracking_id}) has been escalated.")
        if complaint.status == "Assigned":  # the worker never started
            previous = complaint.worker
            replacement = pick_worker(db, complaint, {complaint.assigned_to})
            if replacement:
                notify(db, previous, complaint,
                       f"{complaint.tracking_id} was moved to another worker (deadline passed).")
                assign(db, complaint, replacement, None, f"Reassigned to {replacement.name} after timeout")
    db.commit()
    return len(overdue)
