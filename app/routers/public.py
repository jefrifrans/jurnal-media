"""Router area publik: pencarian & detail jurnal (tanpa login)."""
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from .. import auth, crud
from ..database import get_db
from ..templating import templates

router = APIRouter(tags=["public"])

PAGE_SIZE = 12

BIDANG_OPTIONS = [
    "Teknik", "Sains", "Kedokteran", "Sosial Humaniora",
    "Ekonomi", "Pendidikan", "Hukum", "Pertanian",
]
SINTA_OPTIONS = ["S1", "S2", "S3", "S4", "S5", "S6"]


@router.get("/", response_class=HTMLResponse)
def landing_page(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        request,
        "user/landing.html",
        {
            "current_user": auth.get_current_user(request, db),
            "sinta_options": SINTA_OPTIONS,
            "bidang_options": BIDANG_OPTIONS,
            "bidang_count": len(BIDANG_OPTIONS),
            "total": crud.count_journals(db),
        },
    )


@router.get("/cari", response_class=HTMLResponse)
def search_page(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(
        request,
        "user/search.html",
        {
            "current_user": auth.get_current_user(request, db),
            "sinta_options": SINTA_OPTIONS,
            "bidang_options": BIDANG_OPTIONS,
        },
    )


@router.get("/journals/{journal_id}", response_class=HTMLResponse)
def journal_detail(journal_id: int, request: Request, db: Session = Depends(get_db)):
    journal = crud.get_journal(db, journal_id)
    current_user = auth.get_current_user(request, db)
    if journal is None:
        return templates.TemplateResponse(
            request, "user/not_found.html",
            {"current_user": current_user}, status_code=404
        )
    is_bookmarked = bool(
        current_user and journal_id in crud.bookmarked_ids(db, current_user.id)
    )
    return templates.TemplateResponse(
        request, "user/detail.html",
        {"journal": journal, "current_user": current_user, "is_bookmarked": is_bookmarked},
    )


@router.get("/api/search", response_class=HTMLResponse)
def api_search(
    request: Request,
    q: str | None = None,
    sinta: str | None = None,
    bidang: str | None = None,
    fee: str | None = None,
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
):
    """Kembalikan potongan HTML grid hasil (dipanggil via fetch dari search.html)."""
    offset = (page - 1) * PAGE_SIZE
    rows, total = crud.search_journals(
        db, q=q, sinta=sinta, bidang=bidang, fee=fee,
        limit=PAGE_SIZE, offset=offset,
    )
    has_next = offset + len(rows) < total
    return templates.TemplateResponse(
        request,
        "user/_results.html",
        {
            "journals": rows,
            "total": total,
            "page": page,
            "has_next": has_next,
            "has_prev": page > 1,
        },
    )
