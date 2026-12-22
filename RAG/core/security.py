from __future__ import annotations

import hashlib
import re
import time
from collections import defaultdict, deque
from pathlib import Path
from threading import Lock

from core.config import MAX_UPLOAD_BYTES, SUPPORTED_EXTENSIONS

_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")
_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9._ -]+")


def validate_identifier(value: str, label: str = "id") -> str:
    """Strictly validate IDs to eliminate path traversal and injection."""
    cleaned = (value or "").strip()
    if not cleaned or not _SAFE_ID_RE.match(cleaned):
        raise ValueError(f"Invalid {label}: contains disallowed characters.")
    return cleaned


def sanitize_filename(filename: str) -> str:
    """Return a clean, traversal-proof filename preserving extension."""
    raw = Path(filename.replace("\\", "/")).name
    raw = raw.strip().lstrip(".")
    if not raw:
        raise ValueError("Filename cannot be empty.")

    stem = Path(raw).stem
    suffix = Path(raw).suffix.lower()

    clean_stem = _SAFE_NAME_RE.sub("_", stem).strip(" ._")
    clean_stem = re.sub(r"_+", "_", clean_stem)[:100]
    if not clean_stem:
        clean_stem = "document"

    return f"{clean_stem}{suffix}"


def sanitize_slug(name: str, fallback: str = "workspace") -> str:
    clean = re.sub(r"[^a-zA-Z0-9]+", "_", (name or "").strip()).strip("_")
    return (clean or fallback)[:48]


def ensure_within_directory(target: Path, base: Path) -> Path:
    """Guarantee resolved target path resides strictly inside base."""
    resolved_base = base.resolve()
    resolved_target = target.resolve()
    if resolved_target == resolved_base or resolved_base not in resolved_target.parents:
        raise ValueError("Path escapes allowed workspace boundary.")
    return resolved_target


def validate_upload(filename: str, size_bytes: int, max_bytes: int = MAX_UPLOAD_BYTES) -> str:
    clean_name = sanitize_filename(filename)
    ext = Path(clean_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS.keys()))
        raise ValueError(f"Unsupported file format '{ext}'. Supported: {supported}")
    if size_bytes <= 0:
        raise ValueError("Uploaded file is empty.")
    if size_bytes > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise ValueError(f"File exceeds maximum allowed size ({limit_mb:.0f} MB).")
    return clean_name


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class SlidingWindowRateLimiter:
    """Lightweight in-memory per-client sliding window rate limiter."""

    def __init__(self, max_requests: int = 90, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            return True, 0
