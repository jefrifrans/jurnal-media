"""Import jurnal hasil scraping Garuda (garuda.db + covers/) ke DB Rahwana.

Penggunaan:
    python import_garuda.py [path/garuda.db] [path/covers]

Idempotent: jurnal dicocokkan lewat ISSN/E-ISSN; nama hanya dipakai bila
kedua sisi tanpa ISSN (nama generik seperti "Jurnal Kesehatan" banyak kembar).
Jurnal yang sudah ada hanya dilengkapi field yang masih kosong (data kurasi
manual tidak ditimpa). Cover disalin ke app/static/uploads/covers/garuda-{id}.webp.
"""
import shutil
import sqlite3
import sys
from pathlib import Path

from app.database import Base, SessionLocal, engine
from app.models import Journal
from app.utils.upload import COVER_DIR

ROOT = Path(__file__).resolve().parent

# Subject Garuda (Inggris) -> bidang Rahwana (public.BIDANG_OPTIONS).
SUBJECT_BIDANG = {
    "Teknik": (
        "Aerospace Engineering", "Automotive Engineering", "Chemical Engineering, Chemistry & Bioengineering",
        "Civil Engineering, Building, Construction & Architecture", "Computer Science & IT",
        "Control & Systems Engineering", "Electrical & Electronics Engineering", "Energy", "Engineering",
        "Industrial & Manufacturing Engineering", "Materials Science & Nanotechnology",
        "Mechanical Engineering", "Transportation",
    ),
    "Sains": (
        "Astronomy", "Biochemistry, Genetics & Molecular Biology", "Chemistry", "Earth & Planetary Sciences",
        "Environmental Science", "Mathematics", "Physics",
    ),
    "Kedokteran": (
        "Dentistry", "Health Professions", "Immunology & microbiology", "Medicine & Pharmacology",
        "Neuroscience", "Nursing", "Public Health", "Veterinary",
    ),
    "Sosial Humaniora": (
        "Arts", "Humanities", "Languange, Linguistic, Communication & Media",
        "Library & Information Science", "Religion", "Social Sciences",
    ),
    "Ekonomi": ("Economics, Econometrics & Finance", "Decision Sciences, Operations Research & Management"),
    "Pendidikan": ("Education",),
    "Hukum": ("Law, Crime, Criminology & Criminal Justice",),
    "Pertanian": ("Agriculture, Biological Sciences & Forestry",),
}
BIDANG_OF = {s: b for b, subs in SUBJECT_BIDANG.items() for s in subs}


def clean(v):
    v = (v or "").strip()
    return None if v in ("", "-") else v


def fmt_issn(v):
    v = clean(v)
    if v and len(v) == 8 and "-" not in v:
        return f"{v[:4]}-{v[4:]}"
    return v


def issn_key(v):
    k = (v or "").replace("-", "").strip().upper()
    return k if len(k) == 8 and k != "00000000" else None


def to_bidang(subjects):
    out = []
    for s in (subjects or "").split(";"):
        b = BIDANG_OF.get(s.strip())
        if b and b not in out:
            out.append(b)
    return ", ".join(out) or None


def contact_person(raw):
    # Format mentah: "Nama Contact Email x Phone y ..." -> ambil "Nama".
    return clean((raw or "").split(" Contact Email")[0])


def contact_info(r):
    vals = []
    for k in ("site_wa", "phone", "site_phone", "contact_email", "site_email", "mail_official"):
        v = clean(r[k])
        if v and v not in vals:
            vals.append(v)
    return " | ".join(vals) or None


def main(garuda_db=ROOT / "garuda.db", covers_dir=ROOT / "covers"):
    covers_dir = Path(covers_dir)
    COVER_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)

    src = sqlite3.connect(garuda_db)
    src.row_factory = sqlite3.Row
    rows = src.execute("SELECT * FROM journals").fetchall()

    db = SessionLocal()
    by_issn, by_name = {}, {}
    for j in db.query(Journal).all():
        for k in (issn_key(j.issn), issn_key(j.e_issn)):
            if k:
                by_issn[k] = j
        if not (issn_key(j.issn) or issn_key(j.e_issn)):
            by_name[j.nama_jurnal.strip().lower()] = j

    added = updated = covers = 0
    for r in rows:
        nama = clean(r["nama"])
        if not nama:
            continue
        cover = None
        src_cover = covers_dir / f"{r['garuda_id']}.webp"
        if src_cover.exists():
            cover = f"garuda-{r['garuda_id']}.webp"
            dst = COVER_DIR / cover
            if not dst.exists():
                shutil.copyfile(src_cover, dst)
                covers += 1

        data = {
            "nama_jurnal": nama,
            "penerbit": clean(r["publisher"]),
            "issn": fmt_issn(r["issn"]),
            "e_issn": fmt_issn(r["eissn"]),
            "bidang_ilmu": to_bidang(r["subjects"]),
            "url": clean(r["website"]) or clean(r["homepage"]),
            "contact_person": contact_person(r["contact_name"]),
            "contact_info": contact_info(r),
            "cover_image": cover,
        }

        keys = [k for k in (issn_key(data["issn"]), issn_key(data["e_issn"])) if k]
        if keys:
            j = next((by_issn[k] for k in keys if k in by_issn), None)
        else:
            j = by_name.get(nama.lower())
        if j is None:
            j = Journal(**data)
            db.add(j)
            added += 1
        else:
            changed = False
            for k, v in data.items():
                if v and not getattr(j, k):
                    setattr(j, k, v)
                    changed = True
            updated += changed
        for k in (issn_key(j.issn), issn_key(j.e_issn)):
            if k:
                by_issn[k] = j
        if not keys:
            by_name[nama.lower()] = j

    db.commit()
    db.close()
    print(f"Garuda: {len(rows)} baris | ditambah {added} | dilengkapi {updated} | cover disalin {covers}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
