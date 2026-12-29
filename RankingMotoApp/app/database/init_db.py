"""Initialisation ou mise à niveau de la base sans supprimer les courses."""
from pathlib import Path

if __package__:
    from .trial_examples import DatabaseConnection, seed
else:
    from trial_examples import DatabaseConnection, seed


def initialize():
    folder = Path(__file__).resolve().parent
    with DatabaseConnection.get_db_cursor() as cursor:
        for script in ("schema.sql", "datas.sql"):
            cursor.executescript((folder / script).read_text(encoding="utf-8"))
    seed()


if __name__ == "__main__":
    initialize()
    print("Base initialisée avec les trois épreuves de trial 2025.")
