"""Fungsi CRUD untuk Journal & Admin.

Semua akses DB lewat sini supaya router tetap tipis dan mudah dites.
"""
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from . import models
from .database import IS_SQLITE

# Field jurnal yang boleh di-set dari form (cover ditangani terpisah).
JOURNAL_FIELDS = (
    "nama_jurnal",
    "penerbit",
    "issn",
    "e_issn",
    "sinta_score",
    "bidang_ilmu",
    "frequency",
    "url",
    "fee",
    "contact_person",
    "contact_info",
    "akreditasi_no",
)


# ---------- Journal ----------

def get_journal(db: Session, journal_id: int) -> models.Journal | None:
    return db.get(models.Journal, journal_id)


def search_journals(
    db: Session,
    q: str | None = None,
    sinta: str | None = None,
    bidang: str | None = None,
    fee: str | None = None,
    limit: int = 12,
    offset: int = 0,
    newest: bool = False,
) -> tuple[list[models.Journal], int]:
    """Cari jurnal dengan filter + pagination. Mengembalikan (rows, total)."""
    stmt = select(models.Journal)

    if q:
        q = q.strip()
        if IS_SQLITE and len(q) >= 3:  # trigram butuh minimal 3 karakter
            phrase = '"' + q.replace('"', '""') + '"'
            fts = text("SELECT rowid FROM journals_fts WHERE journals_fts MATCH :m").bindparams(m=phrase)
            stmt = stmt.where(models.Journal.id.in_(fts))
        else:
            like = f"%{q}%"
            stmt = stmt.where(or_(
                models.Journal.nama_jurnal.ilike(like),
                models.Journal.penerbit.ilike(like),
                models.Journal.issn.ilike(like),
                models.Journal.e_issn.ilike(like),
            ))
    if sinta:
        stmt = stmt.where(models.Journal.sinta_score == sinta)
    if bidang:
        stmt = stmt.where(models.Journal.bidang_ilmu.ilike(f"%{bidang}%"))
    if fee:
        # "gratis" cocok dengan variasi teks (Gratis/gratis/Free); selain itu berbayar.
        gratis_cond = or_(
            models.Journal.fee.ilike("%gratis%"),
            models.Journal.fee.ilike("%free%"),
        )
        if fee == "gratis":
            stmt = stmt.where(gratis_cond)
        elif fee == "berbayar":
            stmt = stmt.where(~gratis_cond, models.Journal.fee.isnot(None))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    # newest: id autoincrement = urutan input, pakai PK supaya tidak sort 29rb baris.
    order = models.Journal.id.desc() if newest else models.Journal.nama_jurnal.asc()
    stmt = stmt.order_by(order).limit(limit).offset(offset)
    rows = list(db.scalars(stmt).all())
    return rows, total


def create_journal(db: Session, data: dict, cover_image: str | None) -> models.Journal:
    journal = models.Journal(
        **{k: data.get(k) for k in JOURNAL_FIELDS},
        cover_image=cover_image,
    )
    db.add(journal)
    db.commit()
    db.refresh(journal)
    return journal


def update_journal(
    db: Session, journal: models.Journal, data: dict, cover_image: str | None
) -> models.Journal:
    for k in JOURNAL_FIELDS:
        if k in data:
            setattr(journal, k, data[k])
    if cover_image is not None:
        journal.cover_image = cover_image
    db.commit()
    db.refresh(journal)
    return journal


def delete_journal(db: Session, journal: models.Journal) -> None:
    db.delete(journal)
    db.commit()


def count_journals(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(models.Journal)) or 0


def count_by_sinta(db: Session) -> dict[str, int]:
    stmt = (
        select(models.Journal.sinta_score, func.count())
        .group_by(models.Journal.sinta_score)
    )
    return {(score or "Tanpa SINTA"): n for score, n in db.execute(stmt).all()}


# ---------- Admin ----------

def get_admin_by_username(db: Session, username: str) -> models.Admin | None:
    return db.scalar(select(models.Admin).where(models.Admin.username == username))


# ---------- User reguler (Fase 2) ----------

def get_user_by_email(db: Session, email: str) -> models.User | None:
    return db.scalar(select(models.User).where(models.User.email == email))


def create_user(
    db: Session, nama_lengkap: str, email: str, password_hash: str
) -> models.User:
    user = models.User(
        nama_lengkap=nama_lengkap, email=email, password_hash=password_hash
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def list_users_with_counts(db: Session) -> list[tuple[models.User, int]]:
    """Daftar user + jumlah bookmark, terbaru dulu."""
    stmt = (
        select(models.User, func.count(models.Bookmark.id))
        .outerjoin(models.Bookmark, models.Bookmark.user_id == models.User.id)
        .group_by(models.User.id)
        .order_by(models.User.created_at.desc())
    )
    return [(u, n) for u, n in db.execute(stmt).all()]


def delete_user(db: Session, user: models.User) -> None:
    # SQLite tanpa PRAGMA FK: hapus data terkait secara manual.
    db.query(models.Bookmark).filter_by(user_id=user.id).delete()
    db.query(models.SavedSearch).filter_by(user_id=user.id).delete()
    db.delete(user)
    db.commit()


# ---------- Bookmark ----------

def toggle_bookmark(db: Session, user_id: int, journal_id: int) -> bool:
    """Tambah/hapus bookmark. Mengembalikan True jika sekarang ter-bookmark."""
    existing = db.scalar(
        select(models.Bookmark).where(
            models.Bookmark.user_id == user_id,
            models.Bookmark.journal_id == journal_id,
        )
    )
    if existing:
        db.delete(existing)
        db.commit()
        return False
    db.add(models.Bookmark(user_id=user_id, journal_id=journal_id))
    db.commit()
    return True


def bookmarked_ids(db: Session, user_id: int) -> set[int]:
    stmt = select(models.Bookmark.journal_id).where(models.Bookmark.user_id == user_id)
    return set(db.scalars(stmt).all())


def list_bookmarks(db: Session, user_id: int) -> list[models.Journal]:
    stmt = (
        select(models.Journal)
        .join(models.Bookmark, models.Bookmark.journal_id == models.Journal.id)
        .where(models.Bookmark.user_id == user_id)
        .order_by(models.Bookmark.created_at.desc())
    )
    return list(db.scalars(stmt).all())


# ---------- Saved search ----------

def save_search(
    db: Session, user_id: int, q, sinta, bidang, fee
) -> models.SavedSearch:
    def clean(v):
        return v.strip() if isinstance(v, str) and v.strip() else None

    search = models.SavedSearch(
        user_id=user_id, q=clean(q), sinta=clean(sinta),
        bidang=clean(bidang), fee=clean(fee),
    )
    db.add(search)
    db.commit()
    db.refresh(search)
    return search


def list_saved_searches(db: Session, user_id: int) -> list[models.SavedSearch]:
    stmt = (
        select(models.SavedSearch)
        .where(models.SavedSearch.user_id == user_id)
        .order_by(models.SavedSearch.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def delete_saved_search(db: Session, user_id: int, search_id: int) -> bool:
    search = db.get(models.SavedSearch, search_id)
    if search is None or search.user_id != user_id:
        return False
    db.delete(search)
    db.commit()
    return True
