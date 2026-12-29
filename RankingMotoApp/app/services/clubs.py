from difflib import get_close_matches
from unicodedata import normalize, combining

from werkzeug.exceptions import Conflict, NotFound
from ..database.store import rows, transaction


def directory(club, year):
    return rows("""SELECT r.id,r.name,m.year,m.club FROM rider r
                LEFT JOIN membership m ON r.id=m.rider_id
                WHERE (?='' OR instr(lower(m.club), lower(?))>0)
                AND (? IS NULL OR m.year=?) ORDER BY r.name,m.year DESC""", club, club, year, year)


def key(name):
    return "".join(c for c in normalize("NFKD", name.casefold()) if not combining(c) and c.isalnum())


def similar(rider):
    names = rows("SELECT id,name FROM rider")
    current = next((p for p in names if p["id"] == rider), None)
    if not current:
        raise NotFound()
    others = {p["id"]: key(p["name"]) for p in names if p != current}
    matches = get_close_matches(key(current["name"]), others.values(), n=10, cutoff=0.82)
    return current, [p for p in names if others.get(p["id"]) in matches]


def merge(keep, other):
    if keep == other:
        raise Conflict()
    with transaction() as conn:
        run = conn.exec_driver_sql
        if run("SELECT count(*) FROM rider WHERE id IN (?,?)", (keep, other)).scalar() != 2:
            raise NotFound()
        if run("""SELECT 1 FROM membership a JOIN membership b ON a.year=b.year
                  WHERE a.rider_id=? AND b.rider_id=? AND a.club<>b.club""", (keep, other)).first():
            raise Conflict()
        run("UPDATE participation SET rider_id=? WHERE rider_id=?", (keep, other))
        run("INSERT OR IGNORE INTO membership SELECT ?,year,club FROM membership WHERE rider_id=?", (keep, other))
        run("DELETE FROM membership WHERE rider_id=?", (other,))
        run("DELETE FROM rider WHERE id=?", (other,))
