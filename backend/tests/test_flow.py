"""End-to-end API tests. AI is switched off here; detection is faked where a result is needed."""
import io
import os
import tempfile

os.environ["CIVIC_DATA"] = tempfile.mkdtemp()
os.environ["CIVIC_AI"] = "0"
os.environ["CIVIC_DEMO"] = "1"
os.environ.pop("DATABASE_URL", None)

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import ai, auth
from app.main import app


def photo(colour=(120, 90, 60)):
    buffer = io.BytesIO()
    Image.new("RGB", (320, 240), colour).save(buffer, "JPEG")
    return ("p.jpg", buffer.getvalue(), "image/jpeg")


@pytest.fixture(autouse=True)
def fake_ai(monkeypatch):
    monkeypatch.setattr(ai, "mode", lambda: "test")
    monkeypatch.setattr(ai, "detect", lambda path: [{"issue": "pothole", "confidence": 0.7, "box": [0.1, 0.1, 0.6, 0.6]}])
    monkeypatch.setattr(ai, "embed", lambda path: [1.0, 0.0])
    auth._attempts.clear()


@pytest.fixture(scope="module")
def server():
    with TestClient(app) as client:
        yield client


def as_role(role):
    client = TestClient(app)
    assert client.post(f"/api/auth/demo/{role}").status_code == 200
    return client


def category(client, key):
    return next(c["id"] for c in client.get("/api/meta").json()["categories"] if c["key"] == key)


def report(client, key="pothole", lat=9.5, lon=76.5, **extra):
    return client.post("/api/complaints", files={"photo": photo()},
                       data={"category_id": category(client, key), "latitude": lat, "longitude": lon, **extra})


def test_full_life_of_a_complaint(server):
    citizen, worker, officer = as_role("citizen"), as_role("worker"), as_role("authority")
    created = report(citizen, description="deep hole")
    assert created.status_code == 201, created.text
    c = created.json()
    assert c["status"] == "Assigned" and c["worker"] and c["department"] == "Road Maintenance"
    assert c["detected_issue"] == "pothole" and c["due_at"]
    cid = c["id"]

    assigned = officer.get(f"/api/workers").json()
    demo_worker = next(w for w in assigned if w["email"] == "worker.roads@demo.test")
    assert officer.post(f"/api/complaints/{cid}/assign", json={"worker_id": demo_worker["id"]}).status_code == 200

    assert worker.post(f"/api/complaints/{cid}/resolve", files={"photo": photo()}).status_code == 409
    assert worker.post(f"/api/complaints/{cid}/start", json={}).json()["status"] == "In Progress"
    done = worker.post(f"/api/complaints/{cid}/resolve", files={"photo": photo()}, data={"remarks": "filled"}).json()
    assert done["status"] == "Resolved" and done["proof_image"]
    assert citizen.get(done["proof_image"]).headers["content-type"] == "image/jpeg"

    assert citizen.post(f"/api/complaints/{cid}/feedback", json={"rating": 5}).json()["status"] == "Closed"
    assert citizen.post(f"/api/complaints/{cid}/feedback", json={"rating": 5}).status_code == 409
    assert any("Resolved" in n["message"] for n in citizen.get("/api/notifications").json())

    public = TestClient(app).get(f"/api/track/{c['tracking_id']}").json()
    assert public["status"] == "Closed" and "description" not in public


def test_duplicate_is_linked_and_raises_priority(server):
    citizen = as_role("citizen")
    first = report(citizen, lat=9.6, lon=76.6).json()
    second = report(citizen, lat=9.6001, lon=76.6001).json()
    assert second["duplicate_of"] == first["tracking_id"]
    again = citizen.get(f"/api/complaints/{first['id']}").json()
    assert again["report_count"] == 2 and again["priority_score"] > first["priority_score"]
    officer = as_role("authority")
    assert officer.post(f"/api/complaints/{second['id']}/status", json={"status": "Resolved"}).status_code == 409
    far = report(citizen, lat=9.61, lon=76.6).json()
    assert "duplicate_of" not in far


def test_electric_hazard_is_always_high(server):
    c = report(as_role("citizen"), lat=9.7, lon=76.7, hazards="electric_line").json()
    assert c["priority"] == "High"


def test_mismatch_goes_to_review_then_assigned(server):
    citizen, admin = as_role("citizen"), as_role("admin")
    c = report(citizen, key="garbage", lat=9.8, lon=76.8).json()
    assert c["status"] == "Under Review" and not c["worker"]
    ok = admin.post(f"/api/complaints/{c['id']}/review", json={"category_id": category(admin, "pothole")})
    assert ok.status_code == 200
    after = admin.get(f"/api/complaints/{c['id']}").json()
    assert after["status"] == "Assigned" and after["department"] == "Road Maintenance"


def test_timeout_escalates_and_moves_the_task(server):
    citizen, admin = as_role("citizen"), as_role("admin")
    c = report(citizen, lat=9.9, lon=76.9).json()
    after = admin.post(f"/api/complaints/{c['id']}/expire").json()
    assert after["escalated"] is True
    assert after["worker"] != c["worker"]
    assert any(c["tracking_id"] in n["message"] for n in admin.get("/api/notifications").json())


def test_busy_worker_passes_task_on(server):
    citizen, admin, worker = as_role("citizen"), as_role("admin"), as_role("worker")
    c = report(citizen, lat=10.0, lon=77.0).json()
    me = worker.get("/api/auth/me").json()["user"]
    admin.post(f"/api/complaints/{c['id']}/assign", json={"worker_id": me["id"]})
    assert worker.post(f"/api/complaints/{c['id']}/decline", json={}).status_code == 200
    assert admin.get(f"/api/complaints/{c['id']}").json()["assigned_to"] != me["id"]
    assert worker.get(f"/api/complaints/{c['id']}").status_code == 404


def test_staff_need_approval_and_roles_are_enforced(server):
    stranger = TestClient(app)
    body = {"name": "New Officer", "email": "new@x.test", "password": "longenough1", "role": "authority", "department_id": 1}
    assert stranger.post("/api/auth/register", json=body).json()["pending"] is True
    assert stranger.get("/api/complaints").status_code == 401
    assert stranger.post("/api/auth/login", json={"email": "new@x.test", "password": "longenough1"}).status_code == 403
    admin = as_role("admin")
    new_id = next(u["id"] for u in admin.get("/api/users").json() if u["email"] == "new@x.test")
    admin.post(f"/api/users/{new_id}", json={"approved": True})
    assert stranger.post("/api/auth/login", json={"email": "new@x.test", "password": "longenough1"}).status_code == 200
    assert as_role("citizen").get("/api/users").status_code == 403
    assert stranger.post("/api/auth/register", json={**body, "email": "a@x.test", "role": "admin"}).status_code == 422

    other = TestClient(app)
    other.post("/api/auth/register", json={"name": "Other", "email": "o@x.test", "password": "longenough1"})
    mine = report(as_role("citizen"), lat=10.2, lon=77.2).json()
    assert other.get(f"/api/complaints/{mine['id']}").status_code == 404
    assert other.get(f"/api/complaints/{mine['id']}/image").status_code == 404


def test_bad_uploads_are_refused(server):
    citizen = as_role("citizen")
    response = citizen.post("/api/complaints", files={"photo": ("x.jpg", b"not an image", "image/jpeg")},
                            data={"category_id": 1, "latitude": 9, "longitude": 76})
    assert response.status_code == 415
    assert report(citizen, lat=200).status_code == 422


def test_stats(server):
    stats = as_role("admin").get("/api/stats").json()
    assert stats["total"] > 18 and stats["duplicates"] >= 1 and len(stats["daily"]) == 14
