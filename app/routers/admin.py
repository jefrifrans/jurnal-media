"""Router area admin: login, dashboard, dan CRUD jurnal (wajib login).

Halaman HTML (/admin/*) pakai dependency require_login → redirect ke login.
Endpoint API (/api/journals*) juga wajib login → 401 jika belum.
"""
from fastapi import (
    APIRouter, Depends, Form, HTTPException, Query, Request, UploadFile,
)
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from .. import auth, crud
from ..database import get_db
from ..templating import templates
from ..utils import upload

router = APIRouter(tags=["admin"])

SINTA_OPTIONS = ["S1", "S2", "S3", "S4", "S5", "S6"]
ADMIN_PAGE_SIZE = 50


# ---------- Auth ----------

@router.get("/admin/login", response_class=HTMLResponse)
def login_form(request: Request, db: Session = Depends(get_db)):
    if auth.get_current_admin(request, db):
        return RedirectResponse("/admin", status_code=303)
    return templates.TemplateResponse(request, "admin/login.html", {"error": None})


@router.post("/admin/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    ip = auth.client_ip(request)
    wait = auth.login_blocked(ip)
    if wait:
        return templates.TemplateResponse(
            request,
            "admin/login.html",
            {"error": f"Terlalu banyak percobaan. Coba lagi dalam {wait} detik."},
            status_code=429,
        )

    admin = auth.authenticate_admin(db, username, password)
    if admin is None:
        auth.record_login_failure(ip)
        return templates.TemplateResponse(
            request,
            "admin/login.html",
            {"error": "Username atau password salah."},
            status_code=401,
        )
    auth.reset_login_attempts(ip)
    auth.login_session(request, admin)
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/logout")
def logout(request: Request):
    auth.logout_session(request)
    return RedirectResponse("/admin/login", status_code=303)


# ---------- Halaman admin (HTML) ----------

@router.get("/admin", response_class=HTMLResponse)
def dashboard(
    request: Request,
    admin=Depends(auth.require_login),
    db: Session = Depends(get_db),
):
    return templates.TemplateResponse(
        request,
        "admin/dashboard.html",
        {
            "admin": admin,
            "active": "dashboard",
            "total": crud.count_journals(db),
            "by_sinta": crud.count_by_sinta(db),
            "sinta_options": SINTA_OPTIONS,
        },
    )


@router.get("/admin/journals", response_class=HTMLResponse)
def journals_list(
    request: Request,
    q: str | None = None,
    page: int = Query(1, ge=1),
    admin=Depends(auth.require_login),
    db: Session = Depends(get_db),
):
    q = (q or "").strip() or None
    rows, total = crud.search_journals(
        db, q=q, limit=ADMIN_PAGE_SIZE, offset=(page - 1) * ADMIN_PAGE_SIZE, newest=True,
    )
    pages = max(1, -(-total // ADMIN_PAGE_SIZE))
    return templates.TemplateResponse(
        request,
        "admin/list.html",
        {
            "admin": admin, "active": "journals", "journals": rows,
            "total": total, "q": q or "", "page": page, "pages": pages,
        },
    )


@router.get("/admin/journals/new", response_class=HTMLResponse)
def journal_new(request: Request, admin=Depends(auth.require_login)):
    return templates.TemplateResponse(
        request,
        "admin/form.html",
        {
            "admin": admin,
            "active": "new",
            "journal": None,
            "sinta_options": SINTA_OPTIONS,
        },
    )


@router.get("/admin/journals/{journal_id}/edit", response_class=HTMLResponse)
def journal_edit(
    journal_id: int,
    request: Request,
    admin=Depends(auth.require_login),
    db: Session = Depends(get_db),
):
    journal = crud.get_journal(db, journal_id)
    if journal is None:
        return RedirectResponse("/admin/journals", status_code=303)
    return templates.TemplateResponse(
        request,
        "admin/form.html",
        {
            "admin": admin,
            "active": "journals",
            "journal": journal,
            "sinta_options": SINTA_OPTIONS,
        },
    )


@router.get("/admin/users", response_class=HTMLResponse)
def users_list(
    request: Request,
    admin=Depends(auth.require_login),
    db: Session = Depends(get_db),
):
    return templates.TemplateResponse(
        request,
        "admin/users.html",
        {"admin": admin, "active": "users", "users": crud.list_users_with_counts(db)},
    )


# ---------- API CRUD jurnal (multipart/form-data) ----------

def _journal_form(
    nama_jurnal: str = Form(...),
    penerbit: str | None = Form(None),
    issn: str | None = Form(None),
    e_issn: str | None = Form(None),
    sinta_score: str | None = Form(None),
    bidang_ilmu: str | None = Form(None),
    frequency: str | None = Form(None),
    url: str | None = Form(None),
    fee: str | None = Form(None),
    contact_person: str | None = Form(None),
    contact_info: str | None = Form(None),
    akreditasi_no: str | None = Form(None),
) -> dict:
    def clean(v):
        return v.strip() if isinstance(v, str) and v.strip() else (None if v == "" else v)

    url = clean(url)
    # Cegah javascript:/data: yang akan dirender sebagai href di halaman publik.
    if url and not url.lower().startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL harus diawali http:// atau https://.")

    return {
        "nama_jurnal": nama_jurnal.strip(),
        "penerbit": clean(penerbit),
        "issn": clean(issn),
        "e_issn": clean(e_issn),
        "sinta_score": clean(sinta_score),
        "bidang_ilmu": clean(bidang_ilmu),
        "frequency": clean(frequency),
        "url": url,
        "fee": clean(fee),
        "contact_person": clean(contact_person),
        "contact_info": clean(contact_info),
        "akreditasi_no": clean(akreditasi_no),
    }


@router.post("/api/journals")
async def create_journal(
    data: dict = Depends(_journal_form),
    cover: UploadFile | None = None,
    admin=Depends(auth.require_login),
    _csrf=Depends(auth.require_csrf),
    db: Session = Depends(get_db),
):
    cover_name = await upload.save_cover(cover)
    journal = crud.create_journal(db, data, cover_name)
    return JSONResponse(
        {"id": journal.id, "redirect": "/admin/journals"}, status_code=201
    )


@router.put("/api/journals/{journal_id}")
@router.patch("/api/journals/{journal_id}")
async def update_journal(
    journal_id: int,
    data: dict = Depends(_journal_form),
    cover: UploadFile | None = None,
    admin=Depends(auth.require_login),
    _csrf=Depends(auth.require_csrf),
    db: Session = Depends(get_db),
):
    journal = crud.get_journal(db, journal_id)
    if journal is None:
        return JSONResponse({"detail": "Jurnal tidak ditemukan."}, status_code=404)

    cover_name = await upload.save_cover(cover)
    old_cover = journal.cover_image
    crud.update_journal(db, journal, data, cover_name)
    if cover_name and old_cover and old_cover != cover_name:
        upload.delete_cover(old_cover)
    return JSONResponse({"id": journal.id, "redirect": "/admin/journals"})


@router.delete("/api/journals/{journal_id}")
def delete_journal(
    journal_id: int,
    admin=Depends(auth.require_login),
    _csrf=Depends(auth.require_csrf),
    db: Session = Depends(get_db),
):
    journal = crud.get_journal(db, journal_id)
    if journal is None:
        return JSONResponse({"detail": "Jurnal tidak ditemukan."}, status_code=404)
    cover = journal.cover_image
    crud.delete_journal(db, journal)
    upload.delete_cover(cover)
    return JSONResponse({"ok": True})


@router.delete("/api/users/{user_id}")
def delete_user(
    user_id: int,
    admin=Depends(auth.require_login),
    _csrf=Depends(auth.require_csrf),
    db: Session = Depends(get_db),
):
    user = db.get(crud.models.User, user_id)
    if user is None:
        return JSONResponse({"detail": "User tidak ditemukan."}, status_code=404)
    crud.delete_user(db, user)  # cascade hapus bookmark & riwayat
    return JSONResponse({"ok": True})
