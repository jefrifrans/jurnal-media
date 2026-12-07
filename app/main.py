"""FastAPI app + include routers.

Menyusun: SessionMiddleware (login admin), static files, dan exception handler
untuk proteksi route admin (redirect ke login untuk halaman, 401 untuk API).
"""
import ipaddress
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request

load_dotenv()  # muat variabel dari .env jika ada
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .auth import (
    CSRF_COOKIE, CsrfError, client_ip, NotAuthenticated, NotAuthenticatedUser,
    new_csrf_token, redirect_to_login, redirect_to_user_login,
)
from .database import Base, engine
from .routers import admin, public, user

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_SECRET = "ganti-secret-ini-di-produksi"
SECRET_KEY = os.getenv("SECRET_KEY", DEFAULT_SECRET)
# Tolak startup kalau SECRET_KEY masih default / terlalu lemah: kalau bocor,
# penyerang bisa memalsukan cookie sesi = akses admin penuh.
# Set COOKIE_INSECURE=1 hanya untuk dev lokal (HTTP tanpa TLS).
if SECRET_KEY == DEFAULT_SECRET or len(SECRET_KEY) < 32:
    raise RuntimeError(
        "SECRET_KEY belum diset atau terlalu pendek (min 32 karakter). "
        "Buat yang kuat: python -c \"import secrets; print(secrets.token_urlsafe(32))\""
    )

# Di produksi (di balik HTTPS) cookie WAJIB Secure. Default aman = True;
# untuk dev lokal via HTTP, set COOKIE_INSECURE=1.
COOKIE_SECURE = os.getenv("COOKIE_INSECURE", "").lower() not in ("1", "true", "yes")

# --- Allowlist IP untuk area admin ---
# /admin/* dan API admin hanya boleh dari IP/CIDR ini. Default: localhost saja.
# Contoh: ADMIN_ALLOWED_IPS="127.0.0.1,::1,203.0.113.4,10.0.0.0/8"
#
# IP klien:
#  - Direct (VPS/lokal): request.client.host = peer TCP asli.
#  - Di balik reverse proxy / SHARED HOSTING: set TRUST_PROXY=1. App membaca IP
#    asli dari header X-Forwarded-For (default ambil entri PALING KANAN = IP yang
#    dilihat proxy tepercaya, anti-spoof untuk 1 proxy). Ganti nama header via
#    CLIENT_IP_HEADER kalau hosting pakai lain (mis. X-Real-IP, CF-Connecting-IP).
ADMIN_PREFIXES = ("/admin", "/api/journals", "/api/users")


def _parse_networks(raw: str) -> list:
    nets = []
    for part in raw.split(","):
        part = part.strip()
        if part:
            nets.append(ipaddress.ip_network(part, strict=False))
    return nets


ADMIN_ALLOWED = _parse_networks(os.getenv("ADMIN_ALLOWED_IPS", "127.0.0.1,::1"))



def _admin_ip_allowed(request: Request) -> bool:
    try:
        addr = ipaddress.ip_address(client_ip(request))
    except ValueError:
        return False
    return any(addr in net for net in ADMIN_ALLOWED)


app = FastAPI(title="Rahwana — Database Jurnal Ilmiah Indonesia")

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    max_age=60 * 60 * 8,  # 8 jam
    same_site="strict",   # panel admin: blokir pengiriman cookie lintas-situs
    https_only=COOKIE_SECURE,
)

@app.middleware("http")
async def restrict_admin_by_ip(request: Request, call_next):
    path = request.url.path
    if path.startswith(ADMIN_PREFIXES) and not _admin_ip_allowed(request):
        # 404 (bukan 403) agar keberadaan area admin tak terekspos ke publik.
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    return await call_next(request)


# Header keamanan. CSP ketat: semua skrip/CSS dari 'self' (tidak ada inline/CDN);
# img-src menambah blob: untuk preview cover di form admin.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' blob: data:; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}
if COOKIE_SECURE:  # HSTS hanya bermakna di atas HTTPS
    SECURITY_HEADERS["Strict-Transport-Security"] = "max-age=31536000"


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for k, v in SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    return response


@app.middleware("http")
async def ensure_csrf_cookie(request: Request, call_next):
    # Pastikan cookie CSRF ada agar JS bisa membacanya & mengirim di header.
    response = await call_next(request)
    if CSRF_COOKIE not in request.cookies:
        response.set_cookie(
            CSRF_COOKIE, new_csrf_token(),
            max_age=60 * 60 * 8, samesite="strict",
            secure=COOKIE_SECURE, httponly=False,
        )
    return response


app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

app.include_router(public.router)
app.include_router(admin.router)
app.include_router(user.router)


@app.on_event("startup")
def on_startup():
    # Buat tabel jika belum ada (MVP: tanpa Alembic).
    Base.metadata.create_all(bind=engine)


@app.exception_handler(NotAuthenticated)
async def not_authenticated_handler(request: Request, exc: NotAuthenticated):
    # Endpoint API → 401 JSON; halaman biasa → redirect ke login.
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "Perlu login admin."}, status_code=401)
    return redirect_to_login()


@app.exception_handler(CsrfError)
async def csrf_error_handler(request: Request, exc: CsrfError):
    return JSONResponse({"detail": "Token CSRF tidak valid."}, status_code=403)


@app.exception_handler(NotAuthenticatedUser)
async def not_authenticated_user_handler(request: Request, exc: NotAuthenticatedUser):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "Perlu login."}, status_code=401)
    return redirect_to_user_login()
