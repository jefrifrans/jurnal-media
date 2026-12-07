"""Pydantic schemas untuk validasi & serialisasi.

Field jurnal memakai Form() di router (karena create/update pakai
multipart/form-data untuk upload cover), jadi schema di sini terutama
dipakai untuk output/response.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class JournalBase(BaseModel):
    nama_jurnal: str
    penerbit: str | None = None
    issn: str | None = None
    e_issn: str | None = None
    sinta_score: str | None = None
    bidang_ilmu: str | None = None
    frequency: str | None = None
    url: str | None = None
    fee: str | None = None
    contact_person: str | None = None
    contact_info: str | None = None
    akreditasi_no: str | None = None


class JournalOut(JournalBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cover_image: str | None = None
    created_at: datetime
    updated_at: datetime
