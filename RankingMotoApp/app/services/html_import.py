"""Lecture commune des feuilles de passages HTML et des feuilles de trial."""
from datetime import date
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
import requests

from RankingMotoApp.app.database.database_connection import DatabaseConnection
from RankingMotoApp.app.services.trial import save_zones
from .validation import label, integer

LIMIT = 5 * 1024 * 1024


def source(url, upload):
    if len(url) > 2048:
        raise ValueError("URL trop longue")
    if url and upload:
        raise ValueError("Choisir une seule source")
    if upload:
        data = upload.read(LIMIT + 1)
    else:
        address = urlsplit(url)
        if address.scheme not in ("http", "https") or address.netloc.lower() not in ("motott.fr", "www.motott.fr"):
            raise ValueError("Adresse MotoTT invalide")
        with requests.get(url, timeout=(4, 12), stream=True, allow_redirects=False) as response:
            if response.status_code != 200:
                raise ValueError("Page indisponible")
            data = bytearray()
            for chunk in response.iter_content(65536):
                data.extend(chunk)
                if len(data) > LIMIT:
                    break
    if not data or len(data) > LIMIT:
        raise ValueError("Taille invalide")
    return bytes(data)


def rows(data, trial):
    try:
        html = data.decode("utf8")
    except UnicodeDecodeError:
        html = data.decode("cp1252")
    started = False
    for tr in BeautifulSoup(html, "html.parser").find_all("tr"):
        cells = [c.get_text(strip=True) for c in tr.find_all(["td", "th"], recursive=False)]
        if not cells:
            continue
        if not started:
            started = len(cells) >= 4 and cells[2].lower() == "nom" and cells[3].lower() == "tour"
            continue
        if len(cells) < 5:
            raise ValueError("Ligne incomplète")
        pos, number, name, lap, *values = cells
        if not lap.isdecimal() or not 1 <= int(lap) <= 999:
            raise ValueError("Tour invalide")
        if trial:
            scores = [int(x) for x in values]
        else:
            scores = []
            for value in values:
                if not value:
                    scores.append(0)
                elif re.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d", value):
                    h, m = map(int, value.split(":"))
                    scores.append(h * 60 + m)
                else:
                    raise ValueError("Heure invalide")
        yield pos, number, name, int(lap), scores


def import_race(form, data):
    days = integer(form.get("days", 1), 1, 31)
    combined = int(form.get("combined") == "1")
    if form.get("combined") not in (None, "1"):
        raise ValueError("Option invalide")
    if days > 1 and not form.getlist("race_category_id"):
        raise ValueError("Catégorie obligatoire")
    if combined and days == 1:
        raise ValueError("Le combiné nécessite plusieurs journées")
    name = form["race_name"].strip()
    day = date.fromisoformat(form["race_date"]).isoformat()
    categories = [int(n) for n in form.getlist("race_category_id")]
    if not 1900 <= date.fromisoformat(day).year <= 2100:
        raise ValueError("Année hors limites")
    if not name:
        raise ValueError("Nom manquant")
    with DatabaseConnection.get_db_cursor() as cur:
        cur.execute("PRAGMA foreign_keys=ON")
        fmt = cur.execute("SELECT name FROM format WHERE id=?", (form["race_format_id"],)).fetchone()
        if not fmt:
            raise ValueError("Format inconnu")
        trial = fmt[0] == "Trial"
        if trial and days > 1:
            raise ValueError("Classements journaliers réservés aux courses chronométrées")
        cur.execute("INSERT INTO race(name,date,location,serie_id,format_id,days,combined) VALUES(?,?,?,?,?,?,?)",
                    (name, day, form["race_location"], form["race_serie_id"], form["race_format_id"], days, combined))
        race = cur.lastrowid
        cur.executemany("INSERT INTO race_category(race_id,category_id) VALUES(?,?)",
                        [(race, n) for n in categories])
        if data is None:
            return race
        insert_results(cur, race, categories, trial, data)
        return race


def populate(race, data):
    """Attach results only to an empty event. Never overwrite published timings."""
    with DatabaseConnection.get_db_cursor() as cur:
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("BEGIN IMMEDIATE")
        if cur.execute("SELECT 1 FROM participation WHERE race_id=?", (race,)).fetchone():
            from werkzeug.exceptions import Conflict
            raise Conflict()
        fmt = cur.execute("SELECT f.name FROM race r JOIN format f ON r.format_id=f.id WHERE r.id=?",
                          (race,)).fetchone()
        if not fmt:
            raise ValueError("Course absente")
        categories = [r[0] for r in cur.execute("SELECT category_id FROM race_category WHERE race_id=?", (race,))]
        insert_results(cur, race, categories, fmt[0] == "Trial", data)


def insert_results(cur, race, categories, trial, data):
    pilots = {}
    current = None
    for pos, number, rider, lap, values in rows(data, trial):
        if number:
            current = integer(number, 0)
            if current not in pilots:
                rider = label(rider)
                cur.execute("INSERT OR IGNORE INTO rider(name) VALUES(?)", (rider,))
                cur.execute("""INSERT INTO participation(race_id,rider_id,number,category_id,final_position)
                               SELECT ?,id,?,?,? FROM rider WHERE name=?""",
                            (race, current, categories[0] if len(categories)==1 else None,
                             integer(pos) if pos.isdecimal() else None, rider))
                pilots[current] = (cur.lastrowid, rider, {})
        if current is None:
            raise ValueError("Dossard manquant")
        pid, original, laps = pilots[current]
        if lap in laps or (rider and rider != original):
            raise ValueError("Passage incohérent")
        laps[lap] = values
    if not pilots:
        raise ValueError("Aucun résultat")
    for pid, _, laps in pilots.values():
        if trial:
            if sorted(laps) != list(range(1, len(laps)+1)):
                raise ValueError("Tours incomplets")
            save_zones(cur, pid, [laps[i] for i in sorted(laps)])
        else:
            cur.executemany("INSERT INTO chrono(participation_id,current_lap,current_pt,time) VALUES(?,?,?,?)",
                            [(pid, lap, cp, t) for lap in sorted(laps)
                             for cp, t in enumerate(laps[lap], 1)])
