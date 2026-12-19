import io
import secrets
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import ai, auth, config, logic, views
from .db import get_db
from .models import DONE, Category, Complaint, ComplaintUpdate, Feedback, User, now

router = APIRouter()
Image.MAX_IMAGE_PIXELS = 40_000_000


def save_photo(upload: UploadFile) -> str:
    """Validate, downscale and re-encode. Re-encoding drops EXIF and anything hidden in the file."""
    raw = upload.file.read(config.MAX_UPLOAD + 1)
    if len(raw) > config.MAX_UPLOAD:
        raise HTTPException(413, "Photo is larger than 8 MB.")
    try:
        image = Image.open(io.BytesIO(raw))
        if image.format not in ("JPEG", "PNG", "WEBP"):
            raise HTTPException(415, "Use a JPG, PNG or WebP photo.")
        image = ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(415, "That file is not a readable photo.")
    image.thumbnail((1600, 1600))
    name = f"{uuid.uuid4().hex}.jpg"
    image.save(config.UPLOADS / name, "JPEG", quality=85)
    return name


def analyse(name: str, category: Category) -> tuple[list[dict], str | None, float | None, str | None]:
    """Run YOLO and decide whether a person has to check the result."""
    if ai.mode() == "off":
        return [], None, None, "AI is not available. Check the category by hand."
    boxes = ai.detect(config.UPLOADS / name)
    chosen = next((b for b in boxes if b["issue"] == category.key), None)
    if chosen:
        return boxes, chosen["issue"], chosen["confidence"], None
    best = boxes[0] if boxes else None
    detected, confidence = (best["issue"], best["confidence"]) if best else (None, None)
    reason = None
    if category.key in ai.DETECTABLE:  # the model should have seen it
        reason = (f"Photo looks like {detected.replace('_', ' ')}, not {category.name.lower()}."
                  if detected else f"AI could not see a {category.name.lower()} in the photo.")
    return boxes, detected, confidence, reason


def visible(complaint: Complaint, user: User) -> bool:
    if user.role == "admin" or complaint.user_id == user.id:
        return True
    return user.role == "authority" and logic.in_charge(user, complaint.parent or complaint)


def get_visible(db, complaint_id: int, user: User) -> Complaint:
    complaint = db.get(Complaint, complaint_id)
    if not complaint or not visible(complaint, user):
        raise HTTPException(404, "Complaint not found.")
    return complaint


@router.get("/meta")
def meta(db=Depends(get_db)):
    from .models import Department, Zone
    return {
        "categories": [{"id": c.id, "key": c.key, "name": c.name, "department": c.department.name,
                        "ai": c.key in ai.DETECTABLE}
                       for c in db.scalars(select(Category).where(Category.active).order_by(Category.id))],
        "departments": [{"id": d.id, "name": d.name} for d in db.scalars(select(Department).order_by(Department.id))],
        "zones": [{"id": z.id, "name": z.name, "latitude": z.latitude, "longitude": z.longitude}
                  for z in db.scalars(select(Zone).order_by(Zone.id))],
        "hazards": list(logic.HAZARDS), "ai": ai.mode(), "demo": config.DEMO_MODE,
        "radius_km": config.AUTHORITY_RADIUS_KM,
    }


@router.post("/analyse")
def preview(request: Request, photo: UploadFile = File(...), category_id: int = Form(...), db=Depends(get_db)):
    """Instant AI result while the citizen is still filling the form. Nothing is stored."""
    auth.throttle(f"analyse:{request.client.host}", limit=40)
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(422, "Choose a category.")
    name = save_photo(photo)
    try:
        boxes, detected, confidence, reason = analyse(name, category)
    finally:
        (config.UPLOADS / name).unlink(missing_ok=True)
    suggestion = None
    if detected and detected != category.key:
        other = db.scalar(select(Category).where(Category.key == detected, Category.active))
        suggestion = {"id": other.id, "name": other.name} if other else None
    return {"boxes": boxes, "detected_issue": detected, "confidence": confidence,
            "review_reason": reason, "suggestion": suggestion, "ai": ai.mode()}


@router.post("/complaints", status_code=201)
def create(
    request: Request,
    response: Response,
    category_id: int = Form(...),
    latitude: float = Form(..., ge=-90, le=90),
    longitude: float = Form(..., ge=-180, le=180),
    description: str = Form("", max_length=1000),
    address: str = Form("", max_length=200),
    hazards: str = Form(""),
    photo: UploadFile = File(...),
    user: User | None = Depends(auth.visitor),
    db=Depends(get_db),
):
    """Anyone can report, without an account."""
    if user and user.role != "citizen":
        raise HTTPException(403, "Sign out to report an issue as a normal user.")
    auth.throttle(f"create:{request.client.host}", limit=30, window=3600)
    category = db.get(Category, category_id)
    if not category or not category.active:
        raise HTTPException(422, "Choose a category.")
    name = save_photo(photo)
    boxes, detected, confidence, reason = analyse(name, category)
    user = user or auth.new_guest(response, db)

    while True:
        tracking = f"CIV-{now().year}-{secrets.randbelow(900000) + 100000}"
        if not db.scalar(select(Complaint.id).where(Complaint.tracking_id == tracking)):
            break
    zone = logic.nearest_zone(db, latitude, longitude)
    complaint = Complaint(
        tracking_id=tracking, user_id=user.id, category_id=category.id, category=category,
        description=description.strip(), address=address.strip(),
        latitude=latitude, longitude=longitude,
        hazards=[h for h in hazards.split(",") if h in logic.HAZARDS],
        image=name, embedding=ai.embed(config.UPLOADS / name),
        boxes=boxes, detected_issue=detected, confidence=confidence, review_reason=reason,
        department_id=category.department_id, zone_id=zone.id if zone else None, report_count=1,
    )
    original = logic.find_duplicate(db, complaint)
    db.add(complaint)
    db.flush()
    logic.score(db, complaint, category)
    db.flush()
    db.refresh(complaint)

    if original:
        complaint.parent_id = original.id
        complaint.status = original.status
        complaint.review_reason = None
        original.report_count += 1
        original.hazards = sorted(set(original.hazards or []) | set(complaint.hazards))
        logic.score(db, original, original.category)
        db.add(ComplaintUpdate(complaint_id=original.id, status=original.status,
                               remarks=f"Reported again ({tracking}); {original.report_count} reports"))
        logic.notify(db, user, complaint,
                     f"{tracking}: this issue was already reported as {original.tracking_id}. "
                     "Your report raises its priority.")
    else:
        logic.set_status(db, complaint, "Submitted", user, "Complaint received", tell_citizen=False)
        if reason:
            logic.set_status(db, complaint, "Under Review", None, reason)
            for officer in logic.officers(db, complaint):
                logic.notify(db, officer, complaint, f"{tracking} needs review: {reason}")
        else:
            logic.auto_assign(db, complaint)
    db.commit()
    db.refresh(complaint)
    return views.detail(db, complaint, user)


@router.get("/complaints")
def list_complaints(
    status: str | None = None, priority: str | None = None, q: str = "",
    user: User = Depends(auth.current_user), db=Depends(get_db),
):
    query = select(Complaint)
    if user.role == "citizen":
        query = query.where(Complaint.user_id == user.id)
    else:
        query = query.where(Complaint.parent_id.is_(None))
        if user.role == "authority":
            query = query.where(logic.around(user))
    if priority:
        query = query.where(Complaint.priority == priority)
    if status:
        query = query.where(Complaint.status == status) if status != "open" else query.where(
            Complaint.status.not_in(DONE))
    if q:
        like = f"%{q[:60]}%"
        query = query.where(Complaint.tracking_id.ilike(like) | Complaint.address.ilike(like)
                            | Complaint.description.ilike(like))
    if user.role == "citizen":
        query = query.order_by(Complaint.id.desc())
    else:
        query = query.order_by(Complaint.status.in_(DONE), Complaint.escalated.desc(),
                               Complaint.priority_score.desc(), Complaint.id)
    rows = [row for row in db.scalars(query) if visible(row, user)][:500]
    result = []
    for row in rows:
        data = views.complaint(row)
        if row.parent:
            data.update(status=row.parent.status, priority=row.parent.priority,
                        duplicate_of=row.parent.tracking_id)
        result.append(data)
    return result


@router.get("/complaints/{complaint_id}")
def get_complaint(complaint_id: int, user: User = Depends(auth.current_user), db=Depends(get_db)):
    return views.detail(db, get_visible(db, complaint_id, user), user)


@router.get("/track/{tracking_id}")
def track(tracking_id: str, request: Request, db=Depends(get_db)):
    """Public status check: progress only, no photo, no names, no exact location."""
    auth.throttle(f"track:{request.client.host}", limit=60)
    complaint = db.scalar(select(Complaint).where(Complaint.tracking_id == tracking_id.strip().upper()))
    if not complaint:
        raise HTTPException(404, "No complaint has that tracking ID.")
    main = complaint.parent or complaint
    history = db.scalars(select(ComplaintUpdate).where(ComplaintUpdate.complaint_id == main.id)
                         .order_by(ComplaintUpdate.id)).all()
    return {
        "tracking_id": complaint.tracking_id, "category": complaint.category.name,
        "department": complaint.department.name, "zone": complaint.zone.name if complaint.zone else None,
        "status": main.status, "priority": main.priority, "created_at": views.iso(complaint.created_at),
        "report_count": main.report_count,
        "history": [{"status": h.status, "at": views.iso(h.updated_at)} for h in history],
    }


def _photo(name: str | None):
    if not name or not (config.UPLOADS / name).exists():
        raise HTTPException(404, "No photo.")
    return FileResponse(config.UPLOADS / name, media_type="image/jpeg",
                        headers={"Cache-Control": "private, max-age=3600"})


@router.get("/complaints/{complaint_id}/image")
def image(complaint_id: int, user: User = Depends(auth.current_user), db=Depends(get_db)):
    return _photo(get_visible(db, complaint_id, user).image)


@router.get("/complaints/{complaint_id}/proof")
def proof(complaint_id: int, user: User = Depends(auth.current_user), db=Depends(get_db)):
    complaint = get_visible(db, complaint_id, user)
    return _photo((complaint.parent or complaint).proof_image)


class Rating(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field("", max_length=300)


@router.post("/complaints/{complaint_id}/feedback")
def feedback(complaint_id: int, body: Rating,
             user: User = Depends(auth.require("citizen")), db=Depends(get_db)):
    complaint = get_visible(db, complaint_id, user)
    main = complaint.parent or complaint
    if main.status not in ("Resolved", "Closed"):
        raise HTTPException(409, "You can rate it after it is resolved.")
    if db.scalar(select(Feedback).where(Feedback.complaint_id == complaint.id)):
        raise HTTPException(409, "You have already rated this.")
    db.add(Feedback(complaint_id=complaint.id, rating=body.rating, comment=body.comment.strip()))
    if main.id == complaint.id and main.status == "Resolved":
        logic.set_status(db, main, "Closed", user, f"Citizen rated {body.rating}/5", tell_citizen=False)
    db.commit()
    return views.detail(db, complaint, user)
