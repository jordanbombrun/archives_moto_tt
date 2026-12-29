"""Podiums TR1 publiés par la Ligue IDF (totaux par tour, sans ventilation par zone).
https://liguemoto-idf.org/4A/index.php/resultats/trial/resultats-trial-2025
"""
if __package__:
    from .database_connection import DatabaseConnection
else:
    from database_connection import DatabaseConnection

EVENTS = [
    ("Maisse", "2025-03-30", [
        (1, "LANDRY Kevin", (16, 3, 8)), (2, "VERSTRAETE Lucas", (22, 23, 13)),
        (10, "HUGUENIN Jules", (24, 29, 14))]),
    ("Nemours", "2025-05-04", [
        (1, "LANDRY Kevin", (5, 16, 2)), (6, "BESNARD Hugo", (18, 16, 12)),
        (2, "VERSTRAETE Lucas", (24, 19, 19))]),
    ("Marcoussis", "2025-06-08", [
        (1, "LANDRY Kevin", (6, 6, 5)), (3, "VERSTRAETE Lucas", (34, 22, 28)),
        (2, "FIALETOUX Maxime", (46, 34, 33))]),
]


def seed():
    with DatabaseConnection.get_db_cursor() as cur:
        series = cur.execute("SELECT id FROM serie WHERE name=? AND year=2025",
                             ("Championnat de Ligue Île-de-France Trial",)).fetchone()[0]
        category = cur.execute("SELECT id FROM category WHERE name='TR1'").fetchone()[0]
        fmt = cur.execute("SELECT id FROM format WHERE name='Trial'").fetchone()[0]
        for town, day, podium in EVENTS:
            cur.execute("INSERT OR IGNORE INTO race(name,date,location,serie_id,format_id) VALUES(?,?,?,?,?)",
                        ("Trial de " + town, day, town, series, fmt))
            if not cur.rowcount:
                continue
            race = cur.lastrowid
            cur.execute("INSERT INTO race_category(race_id,category_id,nb_lap) VALUES(?,?,3)", (race, category))
            for rank, (number, name, totals) in enumerate(podium, 1):
                cur.execute("INSERT OR IGNORE INTO rider(name) VALUES(?)", (name,))
                cur.execute("""INSERT INTO participation(race_id,rider_id,number,category_id,final_position)
                               SELECT ?,id,?,?,? FROM rider WHERE name=?""", (race, number, category, rank, name))
                pid = cur.lastrowid
                cur.executemany("INSERT INTO trial_summary VALUES(?,?,?)",
                                [(pid, i, n) for i, n in enumerate(totals, 1)])


if __name__ == "__main__":
    seed()
