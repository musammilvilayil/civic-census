"""Settings. Everything has a working default; environment variables override."""
import os
import secrets
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("CIVIC_DATA", BACKEND / "data"))
UPLOADS = DATA / "uploads"
MODELS = BACKEND / "models"
FRONTEND_DIST = BACKEND.parent / "frontend" / "dist"

for folder in (DATA, UPLOADS, MODELS):
    folder.mkdir(parents=True, exist_ok=True)


def _secret() -> str:
    path = DATA / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip()


SECRET = os.getenv("CIVIC_SECRET") or _secret()
# MySQL example: mysql+pymysql://user:password@localhost/civic
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA / 'civic.db').as_posix()}")
# One-click demo logins. Set CIVIC_DEMO=0 before putting this on a real server.
DEMO_MODE = os.getenv("CIVIC_DEMO", "1") == "1"
AI_ENABLED = os.getenv("CIVIC_AI", "1") == "1"

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USER)

MAX_UPLOAD = 8 * 1024 * 1024

# An authority is in charge of every incident this close to their location.
AUTHORITY_RADIUS_KM = 10

# Hours allowed before a complaint is escalated.
SLA_HOURS = {"High": 24, "Medium": 72, "Low": 168}
DUPLICATE_RADIUS_M = 50
DUPLICATE_SAME_SPOT_M = 10
DUPLICATE_SIMILARITY = 0.60
