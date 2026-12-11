"""First-run data: departments, zones, categories and (in demo mode) accounts and sample complaints."""
import random
import secrets
from datetime import timedelta

from sqlalchemy import select

from . import auth, config, logic
from .models import (Category, Complaint, ComplaintUpdate, CriticalSite, Department, User, Zone, now)

DEPARTMENTS = ["Road Maintenance", "Sanitation", "Water Authority", "Electrical", "Public Works"]
ZONES = [("Paripally", 8.8119, 76.7614), ("Chathannoor", 8.8560, 76.7180), ("Kollam Town", 8.8932, 76.6141)]
# key, name, department, base severity
CATEGORIES = [
    ("pothole", "Pothole", "Road Maintenance", 60),
    ("garbage", "Garbage", "Sanitation", 45),
    ("waterlogging", "Waterlogging", "Public Works", 65),
    ("water_leakage", "Water Leakage", "Water Authority", 55),
    ("streetlight", "Broken Streetlight", "Electrical", 45),
    ("open_manhole", "Open Manhole", "Public Works", 85),
    ("road_damage", "Road Damage", "Road Maintenance", 55),
    ("infrastructure", "Infrastructure Damage", "Public Works", 60),
    ("other", "Other", "Public Works", 35),
]
SITES = [("Paripally Medical College", "hospital", 8.8199, 76.7567),
         ("UKF College", "school", 8.8112, 76.7745)]
SLUGS = {"Road Maintenance": "roads", "Sanitation": "sanitation", "Water Authority": "water",
         "Electrical": "electrical", "Public Works": "works"}


def run(db) -> None:
    if db.scalar(select(Department.id).limit(1)):
        return
    departments = {name: Department(name=name) for name in DEPARTMENTS}
    zones = [Zone(name=n, latitude=a, longitude=o) for n, a, o in ZONES]
    db.add_all([*departments.values(), *zones])
    db.add_all(CriticalSite(name=n, kind=k, latitude=a, longitude=o) for n, k, a, o in SITES)
    db.flush()
    categories = [Category(key=k, name=n, department=departments[d], base_severity=s)
                  for k, n, d, s in CATEGORIES]
    db.add_all(categories)
    db.flush()
    if config.DEMO_MODE:
        _demo(db, departments, zones, categories)
    db.commit()


def create_admin(db, name: str, email: str, password: str) -> None:
    db.add(User(name=name, email=email.lower(), role="admin", password_hash=auth.hash_password(password)))
    db.commit()


def _demo(db, departments, zones, categories) -> None:
    # Demo accounts are reached with the one-click buttons, so the password is random.
    unused = auth.hash_password(secrets.token_urlsafe(24))

    def user(name, email, role, department=None, zone=None):
        u = User(name=name, email=email, role=role, password_hash=unused,
                 department_id=department.id if department else None, zone_id=zone.id if zone else None)
        db.add(u)
        return u

    citizen = user("Anu Citizen", "citizen@demo.test", "citizen")
    user("Platform Admin", "admin@demo.test", "admin")
    first = ["Arun", "Divya", "Faisal", "Meera", "Rahul"]
    second = ["Biju", "Sneha", "Vishnu", "Lekha", "Jomon"]
    for index, (name, department) in enumerate(departments.items()):
        slug = SLUGS[name]
        user(f"{name} Officer", f"authority.{slug}@demo.test", "authority", department)
        user(first[index], f"worker.{slug}@demo.test", "worker", department, zones[0])
        user(second[index], f"worker2.{slug}@demo.test", "worker", department, zones[1 + index % 2])
    db.flush()

    rng = random.Random(7)
    places = ["Paripally Junction", "Near bus stand", "Medical College road", "Market road",
              "NH 66 service road", "Temple junction", "School lane", "Station road"]
    for number in range(18):
        category = categories[number % 8]
        zone = zones[number % 3]
        age = timedelta(days=rng.randint(0, 12), hours=rng.randint(1, 20))
        complaint = Complaint(
            tracking_id=f"CIV-{now().year}-{100100 + number}", user_id=citizen.id,
            category_id=category.id, category=category, department_id=category.department_id,
            address=f"{places[number % len(places)]}, {zone.name}",
            description=f"Sample report: {category.name.lower()} needs attention.",
            latitude=zone.latitude + rng.uniform(-0.006, 0.006),
            longitude=zone.longitude + rng.uniform(-0.006, 0.006),
            zone_id=zone.id, hazards=["main_road"] if number % 4 == 0 else [], report_count=1 + (number % 5 == 0) * 2,
            boxes=[], created_at=now() - age,
        )
        db.add(complaint)
        db.flush()
        logic.score(db, complaint, category)
        db.add(ComplaintUpdate(complaint_id=complaint.id, updated_by=citizen.id, status="Submitted",
                               remarks="Complaint received", updated_at=complaint.created_at))
        worker = logic.pick_worker(db, complaint)
        stage = ("Assigned", "In Progress", "Resolved")[number % 3]
        complaint.assigned_to, complaint.status = worker.id, stage
        complaint.due_at = now() + timedelta(hours=rng.randint(8, config.SLA_HOURS[complaint.priority] + 8))
        db.add(ComplaintUpdate(complaint_id=complaint.id, status="Assigned",
                               remarks=f"Auto-assigned to {worker.name}",
                               updated_at=complaint.created_at + timedelta(minutes=2)))
        if stage != "Assigned":
            db.add(ComplaintUpdate(complaint_id=complaint.id, updated_by=worker.id, status="In Progress",
                                   remarks="Work started", updated_at=complaint.created_at + age / 3))
        if stage == "Resolved":
            complaint.resolved_at = complaint.created_at + age / 1.5
            db.add(ComplaintUpdate(complaint_id=complaint.id, updated_by=worker.id, status="Resolved",
                                   remarks="Work completed", updated_at=complaint.resolved_at))
