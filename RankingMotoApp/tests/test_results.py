import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

from RankingMotoApp.app import create_app
from RankingMotoApp.app.database.store import migrate
from RankingMotoApp.app.database.database_connection import DatabaseConnection as DB
from RankingMotoApp.app.database.trial_examples import seed

APP = Path(__file__).resolve().parents[1] / "app"
CLIENT = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False}).test_client()
HTML = (APP / "templates/ALESTREM2025.html").read_bytes()


class Results(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = patch.object(DB, "_db_path", tmp.name + "/test.db")
        db.start()
        self.addCleanup(db.stop)
        with DB.get_db_cursor() as cur:
            for script in ("schema", "datas"):
                cur.executescript((APP / "database" / (script + ".sql")).read_text())
        migrate()
        with DB.get_db_cursor() as cur:
            cur.execute("INSERT INTO account VALUES(1, 'test', '!', 1)")
        with CLIENT.session_transaction() as session:
            session["uid"] = 1

    def submit(self, data=None, fmt=4, **options):
        if data is not None:
            options["race_file"] = (io.BytesIO(data), "test.html")
        response = CLIENT.post("/course_ajoutee", data=dict(
            race_name="Alès", race_location="Gard", race_date="2025-01-26",
            race_serie_id="1", race_format_id=str(fmt), race_category_id="1", **options))
        response.request.close()
        response.request.environ["wsgi.input"].close()
        return response

    def test_file(self):
        self.assertEqual(self.submit(HTML).status_code, 303)
        with DB.get_db_cursor() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM participation").fetchone()[0], 543)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM chrono").fetchone()[0], 9470)

    @patch("RankingMotoApp.app.services.html_import.requests.get")
    def test_url(self, get):
        response = MagicMock(status_code=200)
        response.iter_content.return_value = [HTML]
        get.return_value.__enter__.return_value = response
        self.assertEqual(self.submit(race_url="https://motott.fr/live/test.html").status_code, 303)

    def test_invalid(self):
        for result in (self.submit(b"invalid"), self.submit(HTML, race_url="https://motott.fr"),
                       self.submit(race_url="https://example.org")):
            self.assertEqual(result.status_code, 400)
        with DB.get_db_cursor() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM race").fetchone()[0], 0)

    def test_zones(self):
        def sheet(points):
            return ("<table><tr><th>Pos</th><th>No</th><th>Nom</th><th>Tour</th></tr>"
                    "<tr><td>1</td><td>3</td><td>Test</td><td>1</td>" +
                    "".join(f"<td>{x}</td>" for x in points) + "</tr></table>").encode()
        for points in ([6], [-1], [1]*11):
            self.assertEqual(self.submit(sheet(points), 10).status_code, 400)
        self.assertEqual(self.submit(sheet([0, 5, 2]), 10).status_code, 303)
        self.assertIn(b"7 points", CLIENT.get("/details_courses/course_id=1&rider_id=1").data)

    def test_lists(self):
        seed()
        seed()
        self.assertEqual(self.submit(HTML).status_code, 303)
        for path in ("/lister_courses", "/lister_courses/serie_id=1"):
            page = CLIENT.get(path)
            self.assertEqual(page.status_code, 200)
            self.assertIn("Alès".encode(), page.data)
            self.assertIn(b"/details_courses/course_id=4", page.data)
        history = CLIENT.get("/lister_courses/rider_id=1")
        self.assertEqual(history.data.count(b"Trial de "), 3)
        self.assertNotIn("Alès".encode(), history.data)
        self.assertEqual(CLIENT.get("/lister_courses/rider_id=9999").status_code, 404)

    def test_details(self):
        self.assertIn(b"race_file", CLIENT.get("/ajouter_course").data)
        self.assertEqual(self.submit(HTML).status_code, 303)
        page = CLIENT.get("/details_courses/course_id=1")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"KABAKCHIEV Teodor", page.data)
        self.assertIn(b"/lister_courses/rider_id=1", page.data)
        details = CLIENT.get("/details_courses/course_id=1&rider_id=1")
        self.assertIn(b"14:34:00", details.data)
        self.assertIn(b"10:07:00", details.data)

    def test_podium(self):
        seed()
        for race, points in enumerate((27, 23, 17), 1):
            page = CLIENT.get(f"/details_courses/course_id={race}&rider_id=1")
            self.assertIn(f"{points} points".encode(), page.data)
            self.assertIn(b"TR1", page.data)
            self.assertNotIn(b"Chronos", page.data)

    def test_trial_limits(self):
        from RankingMotoApp.app.services.trial import save_zones
        with DB.get_db_cursor() as cur:
            with self.assertRaises(ValueError):
                save_zones(cur, 1, [[0]] * 4)
            save_zones(cur, 1, [[5] * 10] * 3)
            self.assertEqual(cur.execute("SELECT SUM(feet) FROM trial_score").fetchone()[0], 150)

    def test_trial_championship_initialization(self):
        from RankingMotoApp.app.database.init_db import initialize

        for _ in range(2):
            initialize()
            with DB.get_db_cursor() as cur:
                series = cur.execute("SELECT id FROM serie WHERE name LIKE '%Trial' AND year=2025").fetchone()[0]
                counts = cur.execute("""SELECT count(DISTINCT r.id), count(p.id)
                                        FROM race r LEFT JOIN participation p ON p.race_id=r.id
                                        WHERE r.serie_id=?""", (series,)).fetchone()
                self.assertEqual(counts, (3, 9))
            page = CLIENT.get(f"/lister_courses/serie_id={series}")
            self.assertEqual(page.status_code, 200)
            for town in ("Maisse", "Nemours", "Marcoussis"):
                self.assertEqual(page.data.count(f"Trial de {town}".encode()), 1)

    def test_alestrem_initialization(self):
        from RankingMotoApp.app.database.init_db import initialize

        initialize()
        initialize()
        with DB.get_db_cursor() as cur:
            [(race, series)] = cur.execute(
                "SELECT id,serie_id FROM race WHERE name='Alès Trêm 2025' AND date='2025-01-26'"
            ).fetchall()
            self.assertEqual(cur.execute(
                "SELECT count(DISTINCT p.id), count(c.id) FROM participation p "
                "JOIN chrono c ON c.participation_id=p.id WHERE p.race_id=?", (race,)
            ).fetchone(), (543, 9470))
            rider = cur.execute("SELECT rider_id FROM participation WHERE race_id=? AND number=4",
                                (race,)).fetchone()[0]
        for path in ("/lister_courses", f"/lister_courses/serie_id={series}"):
            self.assertEqual(CLIENT.get(path).data.count("Alès Trêm 2025".encode()), 1)
        path = f"/details_courses/course_id={race}"
        self.assertIn(b"KABAKCHIEV Teodor", CLIENT.get(path).data)
        self.assertIn(b"14:34:00", CLIENT.get(f"{path}&rider_id={rider}").data)
