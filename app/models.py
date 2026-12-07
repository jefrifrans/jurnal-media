"""SQLAlchemy models.

Struktur field `Journal` sengaja disiapkan menyesuaikan data SINTA agar
scraping di Fase 3 tinggal mapping. Tabel `User` disiapkan untuk Fase 2
(belum dipakai di MVP).
"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Journal(Base):
    __tablename__ = "journals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nama_jurnal: Mapped[str] = mapped_column(String, nullable=False, index=True)
    cover_image: Mapped[str | None] = mapped_column(String, nullable=True)
    penerbit: Mapped[str | None] = mapped_column(String, nullable=True)
    issn: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    e_issn: Mapped[str | None] = mapped_column(String, nullable=True)
    sinta_score: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    bidang_ilmu: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    frequency: Mapped[str | None] = mapped_column(String, nullable=True)
    url: Mapped[str | None] = mapped_column(String, nullable=True)
    fee: Mapped[str | None] = mapped_column(String, nullable=True)
    contact_person: Mapped[str | None] = mapped_column(String, nullable=True)
    contact_info: Mapped[str | None] = mapped_column(String, nullable=True)
    akreditasi_no: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class Admin(Base):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String, unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class User(Base):
    """Fase 2 — user reguler (registrasi mandiri)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nama_lengkap: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Bookmark(Base):
    """Fase 2 — jurnal yang di-bookmark user."""

    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "journal_id", name="uq_bookmark"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    journal_id: Mapped[int] = mapped_column(
        ForeignKey("journals.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class SavedSearch(Base):
    """Fase 2 — pencarian yang disimpan user secara manual."""

    __tablename__ = "saved_searches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    q: Mapped[str | None] = mapped_column(String, nullable=True)
    sinta: Mapped[str | None] = mapped_column(String, nullable=True)
    bidang: Mapped[str | None] = mapped_column(String, nullable=True)
    fee: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
