"""Router user reguler (Fase 2): registrasi, login, bookmark, riwayat pencarian.

Pencarian publik tetap tanpa login. Fitur di sini butuh sesi user (`user_id`),
yang saling eksklusif dengan sesi admin.
"""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import auth, crud
from ..database import get_db
from ..templating import templates

router = APIRouter(tags=["user"])

MIN_PASSWORD = 6
DEFAULT_NEXT = "/akun/bookmark"


def safe_next(url: str | None) -> str:
    """Tujuan setelah login: hanya path internal (cegah open redirect ke situs lain)."""
    if url and url.startswith("/") and not url.startswith("//") and "\\" not in url:
        return url
    return DEFAULT_NEXT


# ---------- Registrasi ----------

@router.get("/daftar", response_class=HTMLResponse)
def register_form(request: Request, next: str | None = None, db: Session = Depends(get_db)):
    next = safe_next(next)
    if auth.get_current_user(request, db):
        return RedirectResponse(next, status_code=303)
    return templates.TemplateResponse(
        request, "user/daftar.html", {"error": None, "values": {}, "next": next}
    )


@router.post("/daftar", response_class=HTMLResponse)
def register_submit(
    request: Request,
    nama_lengkap: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    next: str | None = Form(None),
    db: Session = Depends(get_db),
):
    next = safe_next(next)
    nama_lengkap, email = nama_lengkap.strip(), email.strip().lower()
    values = {"nama_lengkap": nama_lengkap, "email": email}

    def fail(msg: str):
        return templates.TemplateResponse(
            request, "user/daftar.html",
            {"error": msg, "values": values, "next": next}, status_code=400,
        )

    if not nama_lengkap or not email:
        return fail("Nama dan email wajib diisi.")
    if len(password) < MIN_PASSWORD:
        return fail(f"Password minimal {MIN_PASSWORD} karakter.")
    if crud.get_user_by_email(db, email):
        return fail("Email sudah terdaftar.")

    try:
        user = crud.create_user(db, nama_lengkap, email, auth.hash_password(password))
    except IntegrityError:
        db.rollback()
        return fail("Email sudah terdaftar.")

    auth.login_user_session(request, user)
    return RedirectResponse(next, status_code=303)


# ---------- Login / Logout ----------

@router.get("/masuk", response_class=HTMLResponse)
def login_form(request: Request, next: str | None = None, db: Session = Depends(get_db)):
    next = safe_next(next)
    if auth.get_current_user(request, db):
        return RedirectResponse(next, status_code=303)
    return templates.TemplateResponse(request, "user/masuk.html", {"error": None, "next": next})


@router.post("/masuk", response_class=HTMLResponse)
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    next: str | None = Form(None),
    db: Session = Depends(get_db),
):
    next = safe_next(next)
    key = f"user:{auth.client_ip(request)}"  # terpisah dari throttle admin
    wait = auth.login_blocked(key)
    if wait:
        return templates.TemplateResponse(
            request, "user/masuk.html",
            {"error": f"Terlalu banyak percobaan. Coba lagi dalam {wait} detik.", "next": next},
            status_code=429,
        )
    user = auth.authenticate_user(db, email.strip().lower(), password)
    if user is None:
        auth.record_login_failure(key)
        return templates.TemplateResponse(
            request, "user/masuk.html",
            {"error": "Email atau password salah.", "next": next}, status_code=401,
        )
    auth.reset_login_attempts(key)
    auth.login_user_session(request, user)
    return RedirectResponse(next, status_code=303)


@router.post("/keluar")
def logout(request: Request):
    auth.logout_user_session(request)
    return RedirectResponse("/", status_code=303)


# ---------- Halaman personal (butuh login) ----------

@router.get("/akun/bookmark", response_class=HTMLResponse)
def bookmarks_page(
    request: Request,
    user=Depends(auth.require_user),
    db: Session = Depends(get_db),
):
    return templates.TemplateResponse(
        request, "user/bookmarks.html",
        {"current_user": user, "journals": crud.list_bookmarks(db, user.id)},
    )


@router.get("/akun/riwayat", response_class=HTMLResponse)
def history_page(
    request: Request,
    user=Depends(auth.require_user),
    db: Session = Depends(get_db),
):
    return templates.TemplateResponse(
        request, "user/riwayat.html",
        {"current_user": user, "searches": crud.list_saved_searches(db, user.id)},
    )


# ---------- API personal (butuh login) ----------

@router.post("/api/bookmark/{journal_id}")
def toggle_bookmark(
    journal_id: int,
    user=Depends(auth.require_user),
    _csrf=Depends(auth.require_csrf),
    db: Session = Depends(get_db),
):
    if crud.get_journal(db, journal_id) is None:
        return JSONResponse({"detail": "Jurnal tidak ditemukan."}, status_code=404)
    bookmarked = crud.toggle_bookmark(db, user.id, journal_id)
    return JSONResponse({"bookmarked": bookmarked})


@router.post("/api/riwayat")
def save_search(
    q: str | None = Form(None),
    sinta: str | None = Form(None),
    bidang: str | None = Form(None),
    fee: str | None = Form(None),
    user=Depends(auth.require_user),
    _csrf=Depends(auth.require_csrf),
    db: Session = Depends(get_db),
):
    crud.save_search(db, user.id, q, sinta, bidang, fee)
    return JSONResponse({"ok": True})


@router.delete("/api/riwayat/{search_id}")
def delete_search(
    search_id: int,
    user=Depends(auth.require_user),
    _csrf=Depends(auth.require_csrf),
    db: Session = Depends(get_db),
):
    if not crud.delete_saved_search(db, user.id, search_id):
        return JSONResponse({"detail": "Tidak ditemukan."}, status_code=404)
    return JSONResponse({"ok": True})
