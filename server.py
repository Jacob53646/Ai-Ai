#!/usr/bin/env python3
"""
Novaton Services LLC — Backend
Accounts, bookings, and static site hosting.
Pure Python standard library only.

Usage:
    python server.py
    # then open http://localhost:3000
"""

from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import json
import os
import time
import hashlib
import secrets
import re
from datetime import datetime, timezone
from pathlib import Path

PORT = int(os.environ.get("PORT", 3000))
ADMIN_KEY = os.environ.get("ADMIN_KEY", "novaton2026")

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR.parent
USERS_FILE = BASE_DIR / "users.json"
LEADS_FILE = BASE_DIR / "leads.json"
SESSIONS_FILE = BASE_DIR / "sessions.json"

for f, default in ((USERS_FILE, "[]"), (LEADS_FILE, "[]"), (SESSIONS_FILE, "{}")):
    if not f.exists():
        f.write_text(default, encoding="utf-8")

rate_limit = {}
RATE_WINDOW = 15 * 60
RATE_MAX = 20


def check_rate_limit(ip):
    now = time.time()
    stamps = [t for t in rate_limit.get(ip, []) if now - t < RATE_WINDOW]
    if len(stamps) >= RATE_MAX:
        rate_limit[ip] = stamps
        return False
    stamps.append(now)
    rate_limit[ip] = stamps
    return True


def load_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8") or json.dumps(fallback))
    except Exception:
        return fallback


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000)
    return h.hex(), salt


def verify_password(password, password_hash, salt):
    h, _ = hash_password(password, salt)
    return secrets.compare_digest(h, password_hash)


def new_id():
    return secrets.token_hex(8)


def create_session(user_id):
    sessions = load_json(SESSIONS_FILE, {})
    token = secrets.token_urlsafe(32)
    sessions[token] = {
        "userId": user_id,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "expiresAt": time.time() + 60 * 60 * 24 * 30,
    }
    now = time.time()
    sessions = {k: v for k, v in sessions.items() if v.get("expiresAt", 0) > now}
    save_json(SESSIONS_FILE, sessions)
    return token


def get_user_from_token(token):
    if not token:
        return None
    sessions = load_json(SESSIONS_FILE, {})
    sess = sessions.get(token)
    if not sess or sess.get("expiresAt", 0) < time.time():
        return None
    users = load_json(USERS_FILE, [])
    for u in users:
        if u["id"] == sess["userId"]:
            return {k: v for k, v in u.items() if k not in ("passwordHash", "salt")}
    return None


def public_user(u):
    return {
        "id": u["id"],
        "name": u["name"],
        "email": u["email"],
        "phone": u.get("phone", ""),
        "createdAt": u.get("createdAt"),
    }


class NovatonHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(body.decode("utf-8"))
        except Exception:
            return None

    def _token(self):
        auth = self.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        return None

    def _json(self, status, obj):
        payload = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/health":
            return self._json(200, {"status": "ok", "service": "Novaton API"})

        if path == "/api/me":
            user = get_user_from_token(self._token())
            if not user:
                return self._json(401, {"error": "Not logged in"})
            return self._json(200, {"user": user})

        if path == "/api/my-bookings":
            user = get_user_from_token(self._token())
            if not user:
                return self._json(401, {"error": "Not logged in"})
            leads = load_json(LEADS_FILE, [])
            mine = [l for l in leads if l.get("userId") == user["id"] or l.get("email") == user.get("email")]
            return self._json(200, {"bookings": list(reversed(mine))})

        if path == "/api/leads":
            key = (qs.get("key") or [""])[0]
            if key != ADMIN_KEY:
                return self._json(401, {"error": "Unauthorized"})
            leads = load_json(LEADS_FILE, [])
            return self._json(200, {"count": len(leads), "leads": list(reversed(leads))})

        if path == "/api/users":
            key = (qs.get("key") or [""])[0]
            if key != ADMIN_KEY:
                return self._json(401, {"error": "Unauthorized"})
            users = load_json(USERS_FILE, [])
            return self._json(200, {
                "count": len(users),
                "users": [public_user(u) for u in users],
            })

        super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        ip = self.client_address[0]

        if not check_rate_limit(ip):
            return self._json(429, {"success": False, "error": "Too many requests. Try again later."})

        data = self._read_json()
        if data is None:
            return self._json(400, {"success": False, "error": "Invalid JSON body."})

        if path == "/api/register":
            name = (data.get("name") or "").strip()
            email = (data.get("email") or "").strip().lower()
            phone = (data.get("phone") or "").strip()
            password = data.get("password") or ""

            if len(name) < 2:
                return self._json(400, {"success": False, "error": "Please enter your name."})
            if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                return self._json(400, {"success": False, "error": "Please enter a valid email."})
            if len(phone) < 7:
                return self._json(400, {"success": False, "error": "Please enter a valid phone number."})
            if len(password) < 6:
                return self._json(400, {"success": False, "error": "Password must be at least 6 characters."})

            users = load_json(USERS_FILE, [])
            if any(u["email"] == email for u in users):
                return self._json(400, {"success": False, "error": "An account with that email already exists."})

            pw_hash, salt = hash_password(password)
            user = {
                "id": new_id(),
                "name": name[:100],
                "email": email[:120],
                "phone": phone[:30],
                "passwordHash": pw_hash,
                "salt": salt,
                "createdAt": datetime.now(timezone.utc).isoformat(),
            }
            users.append(user)
            save_json(USERS_FILE, users)

            token = create_session(user["id"])
            print(f"[REGISTER] {user['email']} · {user['id']}")
            return self._json(200, {
                "success": True,
                "message": "Account created.",
                "token": token,
                "user": public_user(user),
            })

        if path == "/api/login":
            email = (data.get("email") or "").strip().lower()
            password = data.get("password") or ""

            users = load_json(USERS_FILE, [])
            user = next((u for u in users if u["email"] == email), None)
            if not user or not verify_password(password, user["passwordHash"], user["salt"]):
                return self._json(401, {"success": False, "error": "Invalid email or password."})

            token = create_session(user["id"])
            print(f"[LOGIN] {user['email']}")
            return self._json(200, {
                "success": True,
                "message": "Logged in.",
                "token": token,
                "user": public_user(user),
            })

        if path == "/api/logout":
            token = self._token()
            if token:
                sessions = load_json(SESSIONS_FILE, {})
                sessions.pop(token, None)
                save_json(SESSIONS_FILE, sessions)
            return self._json(200, {"success": True, "message": "Logged out."})

        if path == "/api/quote":
            name = (data.get("name") or "").strip()
            phone = (data.get("phone") or "").strip()
            email = (data.get("email") or "").strip()
            vehicle = data.get("vehicle") or ""
            location = (data.get("location") or "").strip()
            message = (data.get("message") or "").strip()
            present = data.get("present") or ""
            addons = data.get("addons") or []
            total = data.get("total") or ""
            payment = data.get("payment") or ""

            if len(name) < 2:
                return self._json(400, {"success": False, "error": "Please enter your name."})
            if len(phone) < 7:
                return self._json(400, {"success": False, "error": "Please enter a valid phone number."})

            user = get_user_from_token(self._token())

            lead = {
                "id": new_id(),
                "userId": user["id"] if user else None,
                "name": name[:100],
                "phone": phone[:30],
                "email": email[:120],
                "vehicle": str(vehicle)[:80],
                "location": location[:150],
                "message": message[:1000],
                "present": str(present)[:80],
                "addons": addons if isinstance(addons, list) else [str(addons)],
                "total": str(total)[:40],
                "payment": str(payment)[:80],
                "createdAt": datetime.now(timezone.utc).isoformat(),
                "status": "new",
            }

            leads = load_json(LEADS_FILE, [])
            leads.append(lead)
            save_json(LEADS_FILE, leads)
            print(f"[BOOKING] {lead['name']} · {lead['total']} · {lead['id']}")

            return self._json(200, {
                "success": True,
                "message": "Booking saved.",
                "id": lead["id"],
            })

        self.send_error(404)

    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {args[0]}")


def main():
    server = HTTPServer(("0.0.0.0", PORT), NovatonHandler)
    print(f"""
  Novaton backend running at http://localhost:{PORT}
  Website:      http://localhost:{PORT}
  Health:       http://localhost:{PORT}/api/health
  Register:     POST /api/register
  Login:        POST /api/login
  Me:           GET  /api/me
  My bookings:  GET  /api/my-bookings
  Admin leads:  http://localhost:{PORT}/api/leads?key={ADMIN_KEY}
  Admin users:  http://localhost:{PORT}/api/users?key={ADMIN_KEY}
""")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
