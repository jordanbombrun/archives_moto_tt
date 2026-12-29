from collections import defaultdict
from RankingMotoApp.app.database.database_connection import DatabaseConnection


def save_zones(cursor, participation_id, laps):
    if not 1 <= len(laps) <= 3:
        raise ValueError("Nombre de tours invalide")
    for lap, scores in enumerate(laps, 1):
        if not 1 <= len(scores) <= 10 or any(type(n) is not int or not 0 <= n <= 5 for n in scores):
            raise ValueError("Zones invalides")
        cursor.executemany("INSERT INTO trial_score VALUES (?, ?, ?, ?)",
                           [(participation_id, lap, z, n) for z, n in enumerate(scores, 1)])


def results(race_id):
    with DatabaseConnection.get_db_cursor() as cursor:
        rows = cursor.execute("""
            SELECT p.id, s.lap, s.zone, s.feet FROM participation p JOIN (
                SELECT * FROM trial_score
                UNION ALL SELECT participation_id, lap, NULL, points FROM trial_summary
            ) s ON p.id=s.participation_id WHERE p.race_id=? ORDER BY s.lap,s.zone
        """, (race_id,)).fetchall()
    scores = defaultdict(lambda: {"laps": defaultdict(list), "total": 0})
    for pid, lap, zone, points in rows:
        scores[pid]["laps"][lap].append((zone, points))
        scores[pid]["total"] += points
    return scores
