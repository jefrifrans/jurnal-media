"""Simpan & validasi file cover jurnal.

File disimpan di app/static/uploads/covers/; DB hanya menyimpan nama file.
Validasi tipe (jpg/png/webp) dan ukuran maksimum.
"""
import secrets
from pathlib import Path

from fastapi import HTTPException, UploadFile

# app/static/uploads/covers
COVER_DIR = Path(__file__).resolve().parent.parent / "static" / "uploads" / "covers"

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_SIZE = 2 * 1024 * 1024  # 2 MB


async def save_cover(file: UploadFile | None) -> str | None:
    """Simpan cover jika ada. Mengembalikan nama file, atau None jika tidak upload."""
    if file is None or not file.filename:
        return None

    ext = ALLOWED_CONTENT_TYPES.get(file.content_type or "")
    if ext is None:
        raise HTTPException(
            status_code=400,
            detail="Tipe file tidak didukung. Gunakan JPG, PNG, atau WEBP.",
        )

    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(
            status_code=400, detail="Ukuran cover melebihi batas 2 MB."
        )

    COVER_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_hex(8)}{ext}"
    (COVER_DIR / filename).write_bytes(content)
    return filename


def delete_cover(filename: str | None) -> None:
    """Hapus file cover dari disk (best-effort)."""
    if not filename:
        return
    path = COVER_DIR / filename
    if path.exists():
        path.unlink(missing_ok=True)
