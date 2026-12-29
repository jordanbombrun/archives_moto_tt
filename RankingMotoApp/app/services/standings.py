"""Chronométrage en millisecondes. Une case absente ne vaut jamais zéro."""
from collections import defaultdict
from datetime import date, timedelta
import re

from werkzeug.exceptions import BadRequest
from ..database.store import rows, transaction
from .validation import integer, label


def milliseconds(value):
    if not value:
        return None
    if not re.fullmatch(r"[0-9]{1,7}([.,][0-9]{1,3})?", value):
        raise BadRequest()
    seconds, _, fraction = value.replace(",", ".").partition(".")
    return int(seconds) * 1000 + int(fraction.ljust(3, "0"))


def duration(value):
    if value is None:
        return ""
    seconds, ms = divmod(value, 1000)
    minutes, s = divmod(seconds, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02}:{m:02}:{s:02}.{ms:03}"


def save(race, form):
    number = integer(form["number"], 0)
    category = integer(form["category"])
    name = label(form["name"])
    with transaction() as conn:
        run = conn.exec_driver_sql
        if not run("SELECT 1 FROM race_category WHERE race_id=? AND category_id=?",
                   (race["db_id"], category)).first():
            raise BadRequest()
        run("INSERT OR IGNORE INTO rider(name) VALUES(?)", (name,))
        rider = run("SELECT id FROM rider WHERE name=?", (name,)).scalar_one()
        args = (race["db_id"], rider)
        pid = run("SELECT id FROM participation WHERE race_id=? AND rider_id=?", args).scalar()
        if pid is None:
            pid = run("INSERT INTO participation(race_id,rider_id,number,category_id) VALUES(?,?,?,?)",
                      (*args, number, category)).lastrowid
        else:
            run("UPDATE participation SET number=?,category_id=? WHERE id=?", (number, category, pid))
        for day in range(1, race["days"] + 1):
            time = milliseconds(form[f"time_{day}"])
            penalty = milliseconds(form.get(f"penalty_{day}"))
            if time is None and penalty is not None:
                raise BadRequest()
            run("INSERT OR REPLACE INTO daily_result VALUES(?,?,?,?)", (pid, day, time, penalty))
        if race["combined"]:
            rank = form.get("rank")
            total = milliseconds(form.get("total"))
            if total is not None and not rank:
                raise BadRequest()
            run("DELETE FROM official_result WHERE participation_id=?", (pid,))
            if rank:
                run("INSERT INTO official_result VALUES(?,?,?)", (pid, integer(rank), total))


def classify(entries, official=False):
    for entry in entries:
        entry["display"] = duration(entry["ms"])
    key = "rank" if official else "ms"
    entries.sort(key=lambda e: (e["category"], e[key] is None, e[key] or 0, e["number"]))
    if not official:
        previous = {}
        counts = defaultdict(int)
        for e in entries:
            cat = e["category"]
            counts[cat] += 1
            if cat not in previous or previous[cat][0] != e["ms"]:
                previous[cat] = (e["ms"], counts[cat])
            e["rank"] = previous[cat][1]
    return entries


def standings(race, participants):
    daily = {(r["participation_id"], r["day"]): r for r in rows("""
        SELECT d.* FROM daily_result d JOIN participation p ON d.participation_id=p.id
        WHERE p.race_id=?""", race["db_id"])}
    official = {r["participation_id"]: r for r in rows("""
        SELECT o.* FROM official_result o JOIN participation p ON o.participation_id=p.id
        WHERE p.race_id=?""", race["db_id"])}
    tables = []
    totals = defaultdict(int)
    for day in range(1, race["days"] + 1):
        entries = []
        for p in participants:
            pid = p["db_id"]
            record = daily.get((pid, day), {})
            time, penalty = record.get("duration_ms"), record.get("penalty_ms")
            value = time + (penalty or 0) if time is not None else None
            if value is None or totals[pid] is None:
                totals[pid] = None
            else:
                totals[pid] += value
            entries.append(dict(pid=pid, rider_id=p["rider_id"], name=p["name"], number=p["number"], rank=None,
                                category=p["category_name"] or "Sans catégorie", ms=value,
                                time=duration(time), penalty=duration(penalty)))
        when = date.fromisoformat(race["date"]) + timedelta(days=day-1)
        tables.append(dict(title=f"Jour {day} · {when:%d/%m/%Y}", entries=classify(entries)))
    if race["combined"]:
        entries = []
        for p in participants:
            pid = p["db_id"]
            result = official.get(pid, {})
            entries.append(dict(pid=pid, rider_id=p["rider_id"], name=p["name"], number=p["number"],
                                category=p["category_name"] or "Sans catégorie", rank=result.get("rank"),
                                ms=result.get("total_ms") if official else totals[pid]))
        tables.append(dict(title="Combiné officiel" if official else "Combiné calculé",
                           entries=classify(entries, bool(official)), official=bool(official)))
    return tables
