"""Autentikasi admin: hash password, verifikasi login, dan dependency proteksi.

MVP pakai session berbasis cookie (Starlette SessionMiddleware). Yang disimpan
di session hanya `admin_id`, sehingga cookie tetap kecil dan aman.
"""
import os
import secrets
import time
from collections import defaultdict

from fastapi import Depends, Request
from fastapi.responses import RedirectResponse
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from . import crud, models
from .database import get_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Hash dummy untuk menyamakan waktu verifikasi saat akun tak ditemukan,
# supaya lama respons tidak membocorkan username/email yang valid.
_DUMMY_HASH = "$2b$12$v7f3waNV2usfhyejGCfSueo3HShFNy9gFKiZkMkiWn2KVwpyr7bHq"

SESSION_KEY = "admin_id"
USER_SESSION_KEY = "user_id"


# ---------- Rate-limit login (anti brute-force) ----------
# ponytail: throttle in-memory per-proses. Cukup untuk 1 worker MVP; kalau
# multi-worker/scale, pindah ke Redis atau rate-limit di reverse proxy.
_login_attempts: dict[str, list[float]] = defaultdict(list)
LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW = 300  # detik (5 menit)


# IP klien dipakai untuk allowlist admin & rate-limit, jadi satu sumber kebenaran.
# Default: peer TCP. TRUST_PROXY=1 -> baca header proxy (CLIENT_IP_HEADER), entri
# paling kanan (yang ditambah proxy tepercaya; anti-spoof untuk 1 proxy).
TRUST_PROXY = os.getenv("TRUST_PROXY", "").lower() in ("1", "true", "yes")
CLIENT_IP_HEADER = os.getenv("CLIENT_IP_HEADER", "x-forwarded-for").lower()
CLIENT_IP_LEFTMOST = os.getenv("CLIENT_IP_LEFTMOST", "").lower() in ("1", "true", "yes")


def client_ip(request: Request) -> str:
    if TRUST_PROXY:
        raw = request.headers.get(CLIENT_IP_HEADER)
        if raw:
            parts = [p.strip() for p in raw.split(",") if p.strip()]
            if parts:
                return parts[0] if CLIENT_IP_LEFTMOST else parts[-1]
    return request.client.host if request.client else ""


def login_blocked(ip: str) -> int:
    """Detik sisa blokir bila IP melewati batas percobaan, selain itu 0."""
    now = time.time()
    hits = [t for t in _login_attempts.get(ip, []) if now - t < LOGIN_WINDOW]
    _login_attempts[ip] = hits
    if len(hits) >= LOGIN_MAX_ATTEMPTS:
        return int(LOGIN_WINDOW - (now - hits[0])) + 1
    return 0


def record_login_failure(ip: str) -> None:
    _login_attempts[ip].append(time.time())


def reset_login_attempts(ip: str) -> None:
    _login_attempts.pop(ip, None)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def authenticate_admin(db: Session, username: str, password: str) -> models.Admin | None:
    admin = crud.get_admin_by_username(db, username)
    if admin is None:
        verify_password(password, _DUMMY_HASH)  # samakan waktu, cegah enumeration
        return None
    if verify_password(password, admin.password_hash):
        return admin
    return None


def login_session(request: Request, admin: models.Admin) -> None:
    # Sesi admin & user saling eksklusif: login admin membuang sesi user.
    request.session.pop(USER_SESSION_KEY, None)
    request.session[SESSION_KEY] = admin.id


def logout_session(request: Request) -> None:
    request.session.pop(SESSION_KEY, None)


# ---------- User reguler (Fase 2) ----------

def authenticate_user(db: Session, email: str, password: str) -> models.User | None:
    user = crud.get_user_by_email(db, email)
    if user is None:
        verify_password(password, _DUMMY_HASH)  # samakan waktu, cegah enumeration
        return None
    if verify_password(password, user.password_hash):
        return user
    return None


def login_user_session(request: Request, user: models.User) -> None:
    # Saling eksklusif: login user membuang sesi admin.
    request.session.pop(SESSION_KEY, None)
    request.session[USER_SESSION_KEY] = user.id


def logout_user_session(request: Request) -> None:
    request.session.pop(USER_SESSION_KEY, None)


def get_current_user(
    request: Request, db: Session = Depends(get_db)
) -> models.User | None:
    user_id = request.session.get(USER_SESSION_KEY)
    if user_id is None:
        return None
    return db.get(models.User, user_id)


class NotAuthenticatedUser(Exception):
    pass


def require_user(request: Request, db: Session = Depends(get_db)) -> models.User:
    user = get_current_user(request, db)
    if user is None:
        raise NotAuthenticatedUser()
    return user


def redirect_to_user_login() -> RedirectResponse:
    return RedirectResponse(url="/masuk", status_code=303)


# ---------- CSRF (double-submit cookie) ----------
# Defense-in-depth di atas SameSite=Strict. Cookie `csrftoken` (dapat dibaca JS)
# dikirim balik lewat header X-CSRF-Token pada setiap fetch tulis; server
# mencocokkan keduanya. Dipakai untuk endpoint /api/* yang mengubah data.
CSRF_COOKIE = "csrftoken"


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


class CsrfError(Exception):
    pass


def require_csrf(request: Request) -> None:
    cookie = request.cookies.get(CSRF_COOKIE)
    header = request.headers.get("x-csrf-token")
    if not cookie or not header or not secrets.compare_digest(cookie, header):
        raise CsrfError()


def get_current_admin(
    request: Request, db: Session = Depends(get_db)
) -> models.Admin | None:
    admin_id = request.session.get(SESSION_KEY)
    if admin_id is None:
        return None
    return db.get(models.Admin, admin_id)


class RequireLogin:
    """Dependency proteksi route /admin/*.

    - Untuk halaman HTML: redirect ke /admin/login jika belum login.
    - Untuk endpoint API (/api/*): raise 401 (di-handle exception handler).
    """

    def __call__(
        self, request: Request, db: Session = Depends(get_db)
    ) -> models.Admin:
        admin = get_current_admin(request, db)
        if admin is None:
            raise NotAuthenticated()
        return admin


class NotAuthenticated(Exception):
    pass


require_login = RequireLogin()


def redirect_to_login() -> RedirectResponse:
    return RedirectResponse(url="/admin/login", status_code=303)
