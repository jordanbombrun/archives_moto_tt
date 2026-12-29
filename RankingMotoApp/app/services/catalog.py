from .standings import standings
"""Public archive queries shared by Flask and mobile clients."""
from ..database.store import rows
from .trial import results


def series():
    return rows("SELECT id AS db_id,name,year FROM serie ORDER BY year DESC,name")


def races(serie=None, rider=None, race=None):
    records = rows("""
        SELECT r.id db_id,r.name,r.date,r.location,r.days,r.combined,
               s.id sid,s.name series_name,s.year,f.name discipline
        FROM race r JOIN format f ON f.id=r.format_id LEFT JOIN serie s ON s.id=r.serie_id
        WHERE (? IS NULL OR r.serie_id=?) AND (? IS NULL OR r.id=?)
        AND (? IS NULL OR EXISTS (SELECT 1 FROM participation p WHERE p.race_id=r.id AND rider_id=?))
        ORDER BY r.date DESC,r.id""", serie, serie, race, race, rider, rider)
    index = {}
    for item in records:
        item["serie"] = dict(db_id=item["sid"], name=item["series_name"], year=item["year"]) if item["sid"] else None
        item["format"] = dict(name=item["discipline"])
        item["race_categories"] = []
        index[item["db_id"]] = item
    for cat in rows("""SELECT rc.race_id,c.name FROM race_category rc
                       JOIN category c ON c.id=rc.category_id"""):
        if cat["race_id"] in index:
            index[cat["race_id"]]["race_categories"].append(dict(name=cat["name"]))
    return records


def details(race_id, rider_id=None):
    race = races(race=race_id)
    if not race:
        return None
    participants = rows("""
        SELECT p.id db_id,p.number,p.final_position,r.id rider_id,r.name,c.name category_name
        FROM participation p JOIN rider r ON r.id=p.rider_id
        LEFT JOIN category c ON c.id=p.category_id
        WHERE race_id=? AND (? IS NULL OR rider_id=?)
        ORDER BY p.final_position IS NULL,p.final_position,p.number""", race_id, rider_id, rider_id)
    for p in participants:
        p["rider"] = dict(name=p["name"], db_id=p["rider_id"])
        p["category"] = dict(name=p["category_name"]) if p["category_name"] else None
    scores = dict(results(race_id)) if race[0]["discipline"] == "Trial" else {}
    if rider_id is None:
        tables = standings(race[0], participants) if race[0]["days"] > 1 else []
        return dict(race=race[0], participations=participants, scores=scores, tables=tables)
    if not participants:
        return None
    pilot = participants[0]
    times = rows("""SELECT current_lap,current_pt,time FROM chrono WHERE participation_id=?
                    ORDER BY current_lap,current_pt""", pilot["db_id"])
    for row in times:
        h, rem = divmod(round(row["time"] * 60), 3600)
        m, s = divmod(rem, 60)
        row["time_formatted"] = f"{h:02}:{m:02}:{s:02}" if row["time"] else "-"
    return dict(race=race[0], participation=pilot, score=scores.get(pilot["db_id"]), chronos=times)
