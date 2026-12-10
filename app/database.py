"""Konfigurasi engine & session SQLite (via SQLAlchemy).

Pakai SQLAlchemy sejak awal agar migrasi ke PostgreSQL nanti mudah:
cukup ganti DATABASE_URL, sisanya tidak berubah.
"""
import os

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./jurnal.db")

# check_same_thread hanya diperlukan untuk SQLite.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


IS_SQLITE = DATABASE_URL.startswith("sqlite")

# Indeks full-text (FTS5 trigram = substring match seperti LIKE '%q%', case-insensitive).
# Disinkron otomatis oleh trigger, jadi CRUD admin & import tidak perlu tahu.
_FTS_COLS = "nama_jurnal, penerbit, issn, e_issn"
_FTS_SQL = [
    f"""CREATE VIRTUAL TABLE journals_fts USING fts5({_FTS_COLS},
        content='journals', content_rowid='id', tokenize='trigram')""",
    f"""CREATE TRIGGER journals_fts_ai AFTER INSERT ON journals BEGIN
        INSERT INTO journals_fts(rowid, {_FTS_COLS})
        VALUES (new.id, new.nama_jurnal, new.penerbit, new.issn, new.e_issn); END""",
    f"""CREATE TRIGGER journals_fts_ad AFTER DELETE ON journals BEGIN
        INSERT INTO journals_fts(journals_fts, rowid, {_FTS_COLS})
        VALUES ('delete', old.id, old.nama_jurnal, old.penerbit, old.issn, old.e_issn); END""",
    f"""CREATE TRIGGER journals_fts_au AFTER UPDATE ON journals BEGIN
        INSERT INTO journals_fts(journals_fts, rowid, {_FTS_COLS})
        VALUES ('delete', old.id, old.nama_jurnal, old.penerbit, old.issn, old.e_issn);
        INSERT INTO journals_fts(rowid, {_FTS_COLS})
        VALUES (new.id, new.nama_jurnal, new.penerbit, new.issn, new.e_issn); END""",
    "INSERT INTO journals_fts(journals_fts) VALUES ('rebuild')",
]


@event.listens_for(Base.metadata, "after_create")
def _init_fts(target, connection, **kw):
    if not IS_SQLITE:
        return
    exists = connection.execute(
        text("SELECT 1 FROM sqlite_master WHERE name = 'journals_fts'")
    ).first()
    if not exists:
        for sql in _FTS_SQL:
            connection.execute(text(sql))


def get_db():
    """Dependency FastAPI: sediakan session DB per-request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
