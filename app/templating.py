"""Instance Jinja2Templates bersama + helper untuk template.

Dipisah dari main.py agar router bisa mengimpornya tanpa circular import.
"""
import re
from pathlib import Path

from fastapi.templating import Jinja2Templates

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def journal_initials(nama: str | None) -> str:
    """Inisial nama jurnal untuk placeholder cover (maks 2 huruf)."""
    if not nama:
        return "?"
    words = [w for w in nama.split() if w]
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return nama.strip()[:2].upper()


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{6,}\d")


def split_contacts(info: str | None) -> dict:
    """Pecah contact_info campuran ("+62812.. | a@b.id / c@d.id") jadi link.

    HP Indonesia (08.. / 628..) -> WhatsApp (wa.me), nomor lain -> tel:, email -> mailto:.
    """
    out = {"wa": [], "tel": [], "email": []}
    if not info:
        return out
    info = info.replace("\xad", "")  # soft hyphen tak terlihat dari hasil scraping
    for e in dict.fromkeys(EMAIL_RE.findall(info)):
        out["email"].append((e, f"mailto:{e}"))
    seen = set()
    for raw in PHONE_RE.findall(EMAIL_RE.sub(" ", info)):
        digits = re.sub(r"\D", "", raw)
        if digits.startswith("0"):
            digits = "62" + digits[1:]
        if not 9 <= len(digits) <= 15 or digits in seen:
            continue
        seen.add(digits)
        shown = raw.strip()
        if digits.startswith("628"):
            out["wa"].append((shown, f"https://wa.me/{digits}"))
        else:
            out["tel"].append((shown, f"tel:+{digits}"))
    return out


templates.env.filters["initials"] = journal_initials
templates.env.filters["contacts"] = split_contacts
