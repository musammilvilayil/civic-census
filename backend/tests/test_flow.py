"""End-to-end API tests. AI is switched off here; detection is faked where a result is needed."""
import io
import os
import sqlite3
import tempfile

os.environ["CIVIC_DATA"] = tempfile.mkdtemp()
os.environ["CIVIC_AI"] = "0"
os.environ["CIVIC_DEMO"] = "1"
os.environ.pop("DATABASE_URL", None)

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, inspect

from app import ai, auth, db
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
    """Staff sign in. A normal user is just a new browser."""
    client = TestClient(app)
    if role != "citizen":
        assert client.post(f"/api/auth/demo/{role}").status_code == 200
    return client


def category(client, key):
    return next(c["id"] for c in client.get("/api/meta").json()["categories"] if c["key"] == key)


# Demo authorities: Paripally (8.8119, 76.7614), Chathannoor (8.8560, 76.7180), Kollam Town (8.8932, 76.6141)
ONLY_PARIPALLY = 8.77   # at longitude 76.76: inside Paripally's 10 km, outside the others
BETWEEN = (8.830, 76.745)  # inside both Paripally's and Chathannoor's, nearer to Paripally
NOBODY = (9.5, 76.5)


def report(client, key="pothole", lat=ONLY_PARIPALLY, lon=76.76, **extra):
    return client.post("/api/complaints", files={"photo": photo()},
                       data={"category_id": category(client, key), "latitude": lat, "longitude": lon, **extra})


def join(email, lat, lon, name="New Authority"):
    client = TestClient(app)
    body = {"name": name, "email": email, "password": "longenough1", "latitude": lat, "longitude": lon}
    assert client.post("/api/auth/register", json=body).json() == {"pending": True}
    return client


def approve(admin, email, approved=True):
    found = next(u for u in admin.get("/api/users").json() if u["email"] == email)
    assert admin.post(f"/api/users/{found['id']}", json={"approved": approved}).status_code == 200
    return found


def test_full_life_of_a_complaint(server):
    citizen, officer = as_role("citizen"), as_role("authority")
    assert citizen.get("/api/auth/me").json()["user"] is None
    created = report(citizen, description="deep hole")
    assert created.status_code == 201, created.text
    c = created.json()
    assert c["status"] == "Assigned" and c["authority"] == "Paripally Authority" and c["department"] == "Road Maintenance"
    assert c["detected_issue"] == "pothole" and c["due_at"] and c["mine"]
    cid = c["id"]
    assert [x["id"] for x in citizen.get("/api/complaints").json()] == [cid]

    assert officer.post(f"/api/complaints/{cid}/resolve", files={"photo": photo()}).status_code == 409
    assert officer.post(f"/api/complaints/{cid}/start", json={}).json()["status"] == "In Progress"
    for skip in ("Resolved", "Closed"):  # not without an after photo
        assert officer.post(f"/api/complaints/{cid}/status", json={"status": skip}).status_code == 409
    done = officer.post(f"/api/complaints/{cid}/resolve", files={"photo": photo()}, data={"remarks": "filled"}).json()
    assert done["status"] == "Resolved" and done["proof_image"]
    assert citizen.get(done["proof_image"]).headers["content-type"] == "image/jpeg"

    assert citizen.post(f"/api/complaints/{cid}/feedback", json={"rating": 5}).json()["status"] == "Closed"
    assert citizen.post(f"/api/complaints/{cid}/feedback", json={"rating": 5}).status_code == 409
    assert any("Resolved" in n["message"] for n in citizen.get("/api/notifications").json())

    public = TestClient(app).get(f"/api/track/{c['tracking_id']}").json()
    assert public["status"] == "Closed" and "description" not in public


def test_normal_users_only_see_their_own_reports(server):
    mine, other = as_role("citizen"), as_role("citizen")
    c = report(mine, lat=8.765).json()
    assert report(other, lat=8.760).status_code == 201
    for path in ("", "/image"):
        assert mine.get(f"/api/complaints/{c['id']}{path}").status_code == 200
        assert other.get(f"/api/complaints/{c['id']}{path}").status_code == 404
        assert as_role("citizen").get(f"/api/complaints/{c['id']}{path}").status_code == 401
    assert mine.get("/api/users").status_code == 403
    assert mine.post(f"/api/complaints/{c['id']}/start", json={}).status_code == 403
    assert report(as_role("admin"), lat=8.755).status_code == 403


def test_duplicate_is_linked_and_raises_priority(server):
    citizen, neighbour = as_role("citizen"), as_role("citizen")
    first = report(citizen, lat=8.750).json()
    second = report(neighbour, lat=8.7501, lon=76.7601).json()
    assert second["duplicate_of"] == first["tracking_id"]
    again = citizen.get(f"/api/complaints/{first['id']}").json()
    assert again["report_count"] == 2 and again["priority_score"] > first["priority_score"]
    officer = as_role("authority")
    assert officer.post(f"/api/complaints/{second['id']}/status", json={"status": "Resolved"}).status_code == 409
    far = report(citizen, lat=8.745).json()
    assert "duplicate_of" not in far


def test_electric_hazard_is_always_high(server):
    c = report(as_role("citizen"), lat=8.740, hazards="electric_line").json()
    assert c["priority"] == "High"


def test_issue_without_a_box_is_accepted(server, monkeypatch):
    monkeypatch.setattr(ai, "detect", lambda path: [{"issue": "pothole", "confidence": 0.9, "box": None}])
    c = report(as_role("citizen"), lat=8.735).json()
    assert c["status"] == "Assigned" and c["detected_issue"] == "pothole" and c["boxes"][0]["box"] is None


def test_mismatch_goes_to_review_then_assigned(server):
    citizen, officer = as_role("citizen"), as_role("authority")
    c = report(citizen, key="garbage", lat=8.730).json()
    assert c["status"] == "Under Review" and not c["authority"]
    assert any(c["tracking_id"] in n["message"] for n in officer.get("/api/notifications").json())
    ok = officer.post(f"/api/complaints/{c['id']}/review", json={"category_id": category(officer, "pothole")})
    assert ok.status_code == 200
    after = officer.get(f"/api/complaints/{c['id']}").json()
    assert after["status"] == "Assigned" and after["department"] == "Road Maintenance"


def test_an_authority_is_in_charge_of_10_km(server):
    officer, admin = join("edge@x.test", 10.0, 76.0), as_role("admin")
    approve(admin, "edge@x.test")
    officer.post("/api/auth/login", json={"email": "edge@x.test", "password": "longenough1"})
    inside = report(as_role("citizen"), lat=10.0 + 9.9 / 111.2, lon=76.0).json()
    corner = report(as_role("citizen"), lat=10.0 + 9 / 111.2, lon=76.0 + 9 / 109.5).json()  # 12.7 km away
    outside = report(as_role("citizen"), lat=10.0 - 10.1 / 111.2, lon=76.0).json()
    assert inside["authority"] == "New Authority" and inside["status"] == "Assigned"
    assert officer.get(f"/api/complaints/{inside['id']}").status_code == 200
    for c in (corner, outside):
        assert c["authority"] is None and c["status"] == "Submitted"
        assert officer.get(f"/api/complaints/{c['id']}").status_code == 404
        assert officer.post(f"/api/complaints/{c['id']}/start", json={}).status_code == 404
    assert [c["id"] for c in officer.get("/api/complaints").json()] == [inside["id"]]
    assert officer.get("/api/stats").json()["total"] == 1

    # the admin can still give them one from outside
    assert admin.post(f"/api/complaints/{outside['id']}/assign", json={}).status_code == 409
    near = admin.get(f"/api/authorities?complaint_id={outside['id']}").json()[0]
    assert near["name"] == "New Authority" and near["km"] == 10.1
    assert admin.post(f"/api/complaints/{outside['id']}/assign", json={"authority_id": near["id"]}).status_code == 200
    assert len(officer.get("/api/complaints").json()) == 2


def test_timeout_escalates_and_moves_the_task(server):
    citizen, admin = as_role("citizen"), as_role("admin")
    c = report(citizen, lat=BETWEEN[0], lon=BETWEEN[1]).json()
    assert c["authority"] == "Paripally Authority"  # the nearer of the two
    after = admin.post(f"/api/complaints/{c['id']}/expire").json()
    assert after["escalated"] is True
    assert after["authority"] == "Chathannoor Authority"
    assert any(c["tracking_id"] in n["message"] for n in admin.get("/api/notifications").json())


def test_busy_authority_passes_task_on(server):
    citizen, officer = as_role("citizen"), as_role("authority")
    c = report(citizen, lat=BETWEEN[0] + 0.003, lon=BETWEEN[1]).json()
    assert c["authority"] == "Paripally Authority"
    assert officer.post(f"/api/complaints/{c['id']}/decline", json={}).status_code == 200
    assert officer.get(f"/api/complaints/{c['id']}").json()["authority"] == "Chathannoor Authority"
    assert officer.post(f"/api/complaints/{c['id']}/decline", json={}).status_code == 409  # no longer theirs
    assert officer.post(f"/api/complaints/{c['id']}/start", json={}).json()["authority"] == "Paripally Authority"

    alone = report(citizen, lat=8.725).json()
    assert officer.post(f"/api/complaints/{alone['id']}/decline", json={}).status_code == 409
    assert officer.get(f"/api/complaints/{alone['id']}").json()["status"] == "Assigned"


def test_authority_asks_to_join_with_a_location(server):
    admin = as_role("admin")
    waiting = report(as_role("citizen"), lat=NOBODY[0], lon=NOBODY[1]).json()
    assert waiting["status"] == "Submitted" and waiting["authority"] is None
    assert any(waiting["tracking_id"] in n["message"] for n in admin.get("/api/notifications").json())

    officer = join("new@x.test", NOBODY[0] + 0.02, NOBODY[1], name="Alappuzha Authority")
    sign_in = {"email": "new@x.test", "password": "longenough1"}
    assert any("Alappuzha Authority" in n["message"] for n in admin.get("/api/notifications").json())
    assert officer.get("/api/complaints").status_code == 401
    assert officer.post("/api/auth/login", json=sign_in).status_code == 403
    asked = approve(admin, "new@x.test")
    assert asked["role"] == "authority" and asked["latitude"] == NOBODY[0] + 0.02 and not asked["approved"]
    assert officer.post("/api/auth/login", json=sign_in).status_code == 200
    assert officer.get(f"/api/complaints/{waiting['id']}").json()["authority"] == "Alappuzha Authority"

    approve(admin, "new@x.test", approved=False)  # disabled: the work goes back to waiting
    assert officer.get("/api/complaints").status_code == 401
    after = admin.get(f"/api/complaints/{waiting['id']}").json()
    assert after["status"] == "Submitted" and after["authority"] is None


def test_only_three_kinds_of_user(server):
    stranger = TestClient(app)
    body = {"name": "Someone", "email": "a@x.test", "password": "longenough1"}
    assert stranger.post("/api/auth/register", json=body).status_code == 422  # a location is needed
    stranger.post("/api/auth/register", json={**body, "latitude": 11, "longitude": 76, "role": "admin"})
    people = as_role("admin").get("/api/users").json()
    assert {u["role"] for u in people} == {"authority", "admin"}
    assert next(u for u in people if u["email"] == "a@x.test")["role"] == "authority"  # never admin
    for role in ("worker", "citizen"):
        assert stranger.post(f"/api/auth/demo/{role}").status_code == 404


def test_old_database_is_kept_and_a_new_one_started(tmp_path, monkeypatch):
    file = tmp_path / "civic.db"
    old = sqlite3.connect(file)
    old.execute("create table users (id integer, name text)")
    old.execute("insert into users values (1, 'from before')")
    old.commit()
    old.close()
    monkeypatch.setattr(db, "engine", create_engine(f"sqlite:///{file}"))
    db.prepare()
    assert "latitude" in {c["name"] for c in inspect(db.engine).get_columns("users")}
    kept = list(tmp_path.glob("civic-old-*.db"))
    assert len(kept) == 1
    old = sqlite3.connect(kept[0])
    assert old.execute("select name from users").fetchone() == ("from before",)
    old.close()
    db.prepare()  # a current database is left alone
    assert len(list(tmp_path.glob("civic-old-*.db"))) == 1
    db.engine.dispose()


def test_bad_uploads_are_refused(server):
    citizen = as_role("citizen")
    response = citizen.post("/api/complaints", files={"photo": ("x.jpg", b"not an image", "image/jpeg")},
                            data={"category_id": 1, "latitude": 8.72, "longitude": 76.76})
    assert response.status_code == 415
    assert report(citizen, lat=200).status_code == 422


def test_stats(server):
    stats = as_role("admin").get("/api/stats").json()
    assert stats["total"] > 18 and stats["duplicates"] >= 1 and len(stats["daily"]) == 14
