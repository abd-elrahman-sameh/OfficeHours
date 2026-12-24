"""All settings in one place. Values come from the environment or from a .env file."""
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    f = ROOT / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def _domains(name: str, default: str) -> list[str]:
    raw = os.getenv(name) or default
    return [d.strip().lower().lstrip("@") for d in raw.split(",") if d.strip()]


# Students and instructors share the same email domain. The part BEFORE the @ tells them apart:
#   student:     firstname.middlename.studentid@iu.edu.eg   (ends with the student ID)
#   instructor:  firstname.middlename@iu.edu.eg            (no numbers)
UNIVERSITY_DOMAINS = _domains("UNIVERSITY_EMAIL_DOMAINS", "iu.edu.eg")

DB_PATH = Path(os.getenv("DATABASE_PATH") or ROOT / "database" / "officehours.db")
if not DB_PATH.is_absolute():
    DB_PATH = ROOT / DB_PATH

PIN_MINUTES = int(os.getenv("PIN_MINUTES") or 10)
PIN_MAX_ATTEMPTS = 5

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT") or 587)
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_FROM = os.getenv("EMAIL_FROM") or SMTP_USER or "OfficeHours <no-reply@officehours.local>"
SMTP_ENABLED = bool(SMTP_HOST)


def secret_key() -> str:
    """Use SECRET_KEY if given, otherwise create one once and keep it in instance/secret.key."""
    if os.getenv("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    f = ROOT / "instance" / "secret.key"
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip()
