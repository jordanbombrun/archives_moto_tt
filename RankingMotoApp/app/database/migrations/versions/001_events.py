"""Extend existing SQLite archives without rebuilding historical results."""
from alembic import op

revision = "001_events"
down_revision = None


def upgrade():
    op.execute("ALTER TABLE race ADD COLUMN days INTEGER NOT NULL DEFAULT 1 CHECK(days BETWEEN 1 AND 31)")
    op.execute("ALTER TABLE race ADD COLUMN combined INTEGER NOT NULL DEFAULT 0 CHECK(combined IN (0,1))")
    op.execute("""CREATE TABLE daily_result(
        participation_id INTEGER REFERENCES participation(id) ON DELETE CASCADE,
        day INTEGER NOT NULL CHECK(day BETWEEN 1 AND 31),
        duration_ms INTEGER CHECK(duration_ms >= 0),
        penalty_ms INTEGER CHECK(penalty_ms >= 0),
        PRIMARY KEY(participation_id, day))""")
    op.execute("""CREATE TABLE official_result(
        participation_id INTEGER PRIMARY KEY REFERENCES participation(id) ON DELETE CASCADE,
        rank INTEGER NOT NULL CHECK(rank > 0), total_ms INTEGER CHECK(total_ms >= 0))""")
    op.execute("""CREATE TABLE membership(
        rider_id INTEGER REFERENCES rider(id), year INTEGER NOT NULL,
        club TEXT NOT NULL, PRIMARY KEY(rider_id, year))""")
    op.execute("""CREATE TABLE account(
        id INTEGER PRIMARY KEY, login TEXT COLLATE NOCASE UNIQUE NOT NULL,
        password_hash TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0)""")
    op.execute("CREATE UNIQUE INDEX single_admin ON account(admin) WHERE admin=1")
    op.execute("""CREATE TABLE permission(
        account_id INTEGER NOT NULL REFERENCES account(id) ON DELETE CASCADE,
        race_id INTEGER REFERENCES race(id) ON DELETE CASCADE,
        serie_id INTEGER REFERENCES serie(id) ON DELETE CASCADE,
        CHECK((race_id IS NULL) != (serie_id IS NULL)))""")
    op.execute("CREATE INDEX participation_rider ON participation(rider_id)")
    op.execute("CREATE INDEX race_series ON race(serie_id)")
    op.execute("CREATE INDEX chrono_participant ON chrono(participation_id)")
