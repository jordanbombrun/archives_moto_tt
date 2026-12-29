"""Initialisation ou mise à niveau de la base sans supprimer les courses."""
from pathlib import Path
import sys

# Permet aussi le lancement direct documenté dans le README.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from werkzeug.datastructures import MultiDict

from RankingMotoApp.app.database.database_connection import DatabaseConnection
from RankingMotoApp.app.database.store import migrate
from RankingMotoApp.app.database.trial_examples import seed
from RankingMotoApp.app.services.html_import import import_race


def seed_alestrem():
    name, day = "Alès Trêm 2025", "2025-01-26"
    with DatabaseConnection.get_db_cursor() as cursor:
        if cursor.execute("SELECT id FROM race WHERE name=? AND date=?", (name, day)).fetchone():
            return
        series = cursor.execute("SELECT id FROM serie WHERE name=? AND year=2025",
                                ("Extrême challenge",)).fetchone()[0]
        fmt = cursor.execute("SELECT id FROM format WHERE name='Enduro extrême'").fetchone()[0]
        categories = cursor.execute(
            "SELECT id FROM category WHERE name IN ('black','red','green','blue','pink')"
        ).fetchall()
    form = MultiDict(dict(race_name=name, race_date=day, race_location="Alès (Gard)",
                          race_serie_id=series, race_format_id=fmt,
                          race_category_id=[row[0] for row in categories]))
    source = Path(__file__).resolve().parents[1] / "templates" / "ALESTREM2025.html"
    import_race(form, source.read_bytes())


def initialize():
    folder = Path(__file__).resolve().parent
    with DatabaseConnection.get_db_cursor() as cursor:
        for script in ("schema.sql", "datas.sql"):
            cursor.executescript((folder / script).read_text(encoding="utf-8"))
    migrate()
    seed()
    seed_alestrem()


if __name__ == "__main__":
    initialize()
    print("Base initialisée avec Alès Trêm 2025 et les trois épreuves de trial 2025.")
