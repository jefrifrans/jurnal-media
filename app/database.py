"""Konfigurasi engine & session SQLite (via SQLAlchemy).

Pakai SQLAlchemy sejak awal agar migrasi ke PostgreSQL nanti mudah:
cukup ganti DATABASE_URL, sisanya tidak berubah.
"""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./jurnal.db")

# check_same_thread hanya diperlukan untuk SQLite.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """Dependency FastAPI: sediakan session DB per-request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
