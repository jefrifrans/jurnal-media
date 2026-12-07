"""Instance Jinja2Templates bersama + helper untuk template.

Dipisah dari main.py agar router bisa mengimpornya tanpa circular import.
"""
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


templates.env.filters["initials"] = journal_initials
