"""Start the platform and open it in the browser once it is ready.

    python run.py                  start
    python run.py --create-admin   add a real admin account (for use without demo logins)
"""
import getpass
import sys
import threading
import time
import urllib.request
import webbrowser

PORT = 8000
URL = f"http://localhost:{PORT}"


def create_admin():
    from app import seed
    from app.db import Base, Session, engine

    Base.metadata.create_all(engine)
    name, email = input("Name: ").strip(), input("Email: ").strip()
    password = getpass.getpass("Password (8+ characters): ")
    if len(password) < 8 or "@" not in email:
        sys.exit("Needs a valid email and a password of 8 characters or more.")
    with Session() as db:
        seed.run(db)
        seed.create_admin(db, name, email, password)
    print("Admin created.")


def open_when_ready():
    for _ in range(600):
        try:
            urllib.request.urlopen(f"{URL}/api/health", timeout=2)
            webbrowser.open(URL)
            return
        except OSError:
            time.sleep(1)


if __name__ == "__main__":
    if "--create-admin" in sys.argv:
        create_admin()
    else:
        import uvicorn

        print(f"Starting. The browser opens at {URL} when it is ready. Press Ctrl+C to stop.")
        threading.Thread(target=open_when_ready, daemon=True).start()
        uvicorn.run("app.main:app", host="127.0.0.1", port=PORT, log_level="warning")
