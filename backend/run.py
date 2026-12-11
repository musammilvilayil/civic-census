"""Start the platform and open it in the browser once it is ready.

    python run.py                  start
    python run.py --create-admin   add a real admin account (for use without demo logins)
"""
import getpass
import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

FIRST_PORT = int(os.getenv("CIVIC_PORT", "8000"))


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


def announce(url):
    line = "=" * 52
    print(f"\n{line}\n  READY. Open this link:  {url}\n  Stop with Ctrl+C or by closing this window.\n{line}", flush=True)
    if not os.getenv("CIVIC_NO_BROWSER"):
        webbrowser.open(url)


def already_running(url):
    try:
        with urllib.request.urlopen(f"{url}/api/health", timeout=2) as reply:
            return {"ok", "ai", "demo"} <= set(json.load(reply))
    except (OSError, ValueError, TypeError):
        return False


def free_port():
    for port in range(FIRST_PORT, FIRST_PORT + 20):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) != 0:
                return port
    sys.exit(f"No free port between {FIRST_PORT} and {FIRST_PORT + 19}.")


def open_when_ready(url):
    for _ in range(600):
        if already_running(url):
            return announce(url)
        time.sleep(1)


if __name__ == "__main__":
    if "--create-admin" in sys.argv:
        create_admin()
    elif already_running(f"http://localhost:{FIRST_PORT}"):
        announce(f"http://localhost:{FIRST_PORT}")
    else:
        import uvicorn

        port = free_port()
        print("\nStarting the server...", flush=True)
        threading.Thread(target=open_when_ready, args=(f"http://localhost:{port}",), daemon=True).start()
        uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="warning")
