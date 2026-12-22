from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from fastapi import Request

from core.database import AuraDatabase, get_db
from core.models import utc_now

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SESSION_TTL_DAYS = 30
_PBKDF2_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iters_str, salt, expected_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            int(iters_str),
        )
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def normalize_email(email: str) -> str:
    cleaned = (email or "").strip().lower()
    if not _EMAIL_RE.match(cleaned) or len(cleaned) > 160:
        raise ValueError("Please enter a valid email address.")
    return cleaned


def create_user(name: str, email: str, password: str, db: AuraDatabase | None = None) -> dict[str, Any]:
    clean_name = (name or "").strip()[:80]
    if len(clean_name) < 2:
        raise ValueError("Name must be at least 2 characters.")
    clean_email = normalize_email(email)
    if len(password or "") < 6:
        raise ValueError("Password must be at least 6 characters.")

    store = db or get_db()
    uid = uuid4().hex[:16]
    pw_hash = hash_password(password)
    now = utc_now()

    with store.connection() as conn:
        exists = conn.execute("SELECT id FROM users WHERE email = ?", (clean_email,)).fetchone()
        if exists:
            raise ValueError("An account with this email already exists.")
        conn.execute(
            "INSERT INTO users (id, email, name, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (uid, clean_email, clean_name, pw_hash, now),
        )
    return {"id": uid, "email": clean_email, "name": clean_name, "created_at": now}


def authenticate_user(email: str, password: str, db: AuraDatabase | None = None) -> dict[str, Any] | None:
    clean_email = (email or "").strip().lower()
    store = db or get_db()
    with store.connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (clean_email,)).fetchone()
    if not row or not verify_password(password or "", row["password_hash"]):
        return None
    return {"id": row["id"], "email": row["email"], "name": row["name"], "created_at": row["created_at"]}


def create_session(user_id: str, db: AuraDatabase | None = None) -> str:
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    now = datetime.now(timezone.utc)
    expires = (now + timedelta(days=_SESSION_TTL_DAYS)).isoformat()
    store = db or get_db()
    with store.connection() as conn:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (token_hash, user_id, expires, now.isoformat()),
        )
    return raw_token


def get_user_by_token(token: str | None, db: AuraDatabase | None = None) -> dict[str, Any] | None:
    if not token:
        return None
    token_hash = _hash_token(token.strip())
    store = db or get_db()
    with store.connection() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.email, u.name, u.created_at, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
        if not row:
            return None
        try:
            exp = datetime.fromisoformat(row["expires_at"])
            if exp < datetime.now(timezone.utc):
                conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
                return None
        except Exception:
            return None
    return {"id": row["id"], "email": row["email"], "name": row["name"], "created_at": row["created_at"]}


def revoke_session(token: str | None, db: AuraDatabase | None = None) -> None:
    if not token:
        return
    store = db or get_db()
    with store.connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token.strip()),))


def extract_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return request.cookies.get("aura_session")


def get_owner_id(request: Request, db: AuraDatabase | None = None) -> str:
    """
    Returns authenticated user's ID if signed in, otherwise a per-browser
    guest ID from X-Guest-Id header (falling back to 'guest').
    """
    user = get_user_by_token(extract_token(request), db=db)
    if user:
        return f"user:{user['id']}"
    guest = (request.headers.get("x-guest-id") or "").strip()
    if guest and re.match(r"^[a-zA-Z0-9_-]{6,64}$", guest):
        return f"guest:{guest}"
    return "guest"
