"""Password rules, PIN codes, and a tiny login rate limiter."""
import hashlib
import hmac
import re
import secrets
import time
from collections import defaultdict, deque

from werkzeug.security import generate_password_hash

from . import config

COMMON = ("password", "passw0rd", "qwerty", "letmein", "welcome", "iloveyou", "admin", "123456", "abc123", "monkey", "dragon", "football", "university")
SEQUENCES = ("0123", "1234", "2345", "3456", "4567", "5678", "6789", "abcd", "bcde", "cdef", "qwer", "asdf", "zxcv")
SYMBOL = re.compile(r"[^A-Za-z0-9\s]")

PASSWORD_RULES = [
    "10 to 64 characters",
    "an uppercase letter (A-Z)",
    "a lowercase letter (a-z)",
    "a number (0-9)",
    "a symbol such as ! @ # $ %",
    "no spaces",
    "no easy patterns (1234, aaaa, qwerty, password)",
    "nothing from your name or email",
]


def password_problems(pw: str, name: str = "", email: str = "") -> list[str]:
    """Return what is wrong with a password (empty list = strong enough). The browser runs the same checks."""
    p = []
    if not isinstance(pw, str):
        return ["Password must be text."]
    if not 10 <= len(pw) <= 64:
        p.append("Use 10 to 64 characters.")
    if not re.search(r"[A-Z]", pw):
        p.append("Add an uppercase letter.")
    if not re.search(r"[a-z]", pw):
        p.append("Add a lowercase letter.")
    if not re.search(r"\d", pw):
        p.append("Add a number.")
    if not SYMBOL.search(pw):
        p.append("Add a symbol such as ! @ # $ %.")
    if re.search(r"\s", pw):
        p.append("Remove the spaces.")
    low = pw.lower()
    if re.search(r"(.)\1{3,}", pw) or any(s in low for s in SEQUENCES) or any(c in low for c in COMMON):
        p.append("Avoid easy patterns like 1234, aaaa, qwerty or password.")
    parts = [w for w in re.split(r"[^a-z0-9]+", (name or "").lower()) if len(w) >= 3]
    local = (email or "").split("@")[0].lower()
    if len(local) >= 3:
        parts.append(local)
    if any(w in low for w in parts):
        p.append("Don't use your name or email in the password.")
    return p


# ---------- PIN ----------
def new_pin() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def pin_hash(email: str, pin: str) -> str:
    key = config.secret_key().encode()
    return hmac.new(key, f"{email}:{pin}".encode(), hashlib.sha256).hexdigest()


def pin_matches(email: str, pin: str, stored: str) -> bool:
    return hmac.compare_digest(pin_hash(email, pin), stored)


# ---------- rate limit (in memory, per server process) ----------
_hits: dict[str, deque] = defaultdict(deque)


def too_many(key: str, limit: int, window_s: int) -> bool:
    """Record one hit; return True when `key` already made `limit` hits in the last `window_s` seconds."""
    now = time.monotonic()
    q = _hits[key]
    while q and now - q[0] > window_s:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


def clear_hits(key: str) -> None:
    _hits.pop(key, None)


def hash_password(pw: str) -> str:
    """scrypt when this Python has it, otherwise pbkdf2 (both are safe)."""
    try:
        return generate_password_hash(pw, method="scrypt")
    except (ValueError, AttributeError):
        return generate_password_hash(pw, method="pbkdf2:sha256")
