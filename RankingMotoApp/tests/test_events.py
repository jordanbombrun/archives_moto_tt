from unittest import TestCase
from test_results import CLIENT
import test_results


class Events(TestCase):
    setUp = test_results.Results.setUp

    def event(self, days=2, combined=True, series=1):
        form = dict(race_name="Enduro", race_location="Mende", race_date="2026-06-01",
                    race_format_id=1, race_serie_id=series, race_category_id=[1, 2], days=days)
        if combined:
            form["combined"] = "1"
        return CLIENT.post("/course_ajoutee", data=form)

    def save(self, name, times, **options):
        data = dict(name=name, number=1, category=1)
        data.update({f"time_{day}": t for day, t in enumerate(times, 1)})
        data.update(options)
        return CLIENT.post("/courses/1/temps", data=data)

    def tables(self):
        return CLIENT.get("/api/v1/races/1").get_json()["tables"]

    def test_enduro(self):
        self.assertEqual(self.event().status_code, 303)
        self.assertEqual(CLIENT.get("/courses/1/temps").status_code, 200)
        self.assertEqual(self.save("A", ["10.124", "22"], penalty_1="2").status_code, 303)
        self.save("B", ["11", "25"])
        self.save("C", ["1", ""])
        self.save("D", ["99", "99"], category=2)
        first, second, combined = self.tables()
        self.assertEqual([x["name"] for x in first["entries"]], ["C", "B", "A", "D"])
        self.assertEqual(second["entries"][2]["display"], "")
        self.assertEqual([x["rank"] for x in combined["entries"]], [1, 2, 3, 1])
        self.assertEqual(combined["entries"][0]["ms"], 34124)
        self.assertIsNone(combined["entries"][2]["ms"])
        self.assertIn(b"00:00:34.124", CLIENT.get("/details_courses/course_id=1").data)
        self.assertEqual(CLIENT.get("/courses/1/temps?pid=1").status_code, 200)
        self.save("B", ["11", "25"], rank=1, total="36")
        self.assertTrue(self.tables()[-1]["official"])
        self.assertEqual(self.tables()[-1]["entries"][0]["name"], "B")

    def test_separate_days(self):
        self.assertEqual(self.event(combined=False).status_code, 303)
        self.assertEqual(len(self.tables()), 2)

    def test_classic_three_days(self):
        self.event(days=3)
        self.save("Pilote A", ["21", "31", "14"], penalty_3="5")
        self.save("Pilote B", ["20", "30", "20"])
        self.save("Pilote C", ["", "2", "2"])
        self.save("Pilote D", ["21", "30", "19"])
        self.assertEqual(self.save("Erreur", ["10", "-1", "5"]).status_code, 400)
        tables = self.tables()
        self.assertEqual(len(tables), 4)
        self.assertIn("03/06/2026", tables[2]["title"])
        self.assertEqual([r["ms"] for r in tables[-1]["entries"]], [70000, 70000, 71000, None])
        self.assertEqual([r["rank"] for r in tables[-1]["entries"]], [1, 1, 3, 4])

    def test_permissions(self):
        from RankingMotoApp.app.database.store import transaction

        self.event()
        with transaction() as conn:
            conn.exec_driver_sql("INSERT INTO account VALUES(2, 'orga','!',0)")
        client = CLIENT.application.test_client()
        self.assertEqual(client.get("/lister_courses").status_code, 200)
        self.assertEqual(client.get("/ajouter_course").status_code, 401)
        self.assertEqual(client.post("/courses/1/temps").status_code, 403)
        with client.session_transaction() as session:
            session["uid"] = 2
        cli = CLIENT.application.test_cli_runner()
        self.assertEqual(client.get("/courses/1/temps").status_code, 403)
        for option in ("--race", "--series"):
            self.assertEqual(cli.invoke(args=["grant", "orga", option, "1"]).exit_code, 0)
            self.assertEqual(client.get("/courses/1/temps").status_code, 200)
            self.assertEqual(client.post("/course_ajoutee", data=dict(
                race_name="Autre", race_date="2026-03-01", race_location="Alès",
                race_serie_id=2, race_format_id=1)).status_code, 403)
            self.assertEqual(client.post("/ajouter_championnat").status_code, 403)
            self.assertEqual(cli.invoke(args=["grant", "orga", option, "1", "--revoke"]).exit_code, 0)
            self.assertEqual(client.get("/courses/1/temps").status_code, 403)

    def test_csrf_and_auth(self):
        from bs4 import BeautifulSoup
        from RankingMotoApp.app import create_app

        app = create_app({"TESTING": True})
        client = app.test_client()
        self.assertEqual(client.post("/connexion").status_code, 400)
        runner = app.test_cli_runner()
        password = "local-test-only"
        self.assertEqual(runner.invoke(args=["account", "orga"], input=(password+"\n")*2).exit_code, 0)
        page = BeautifulSoup(client.get("/connexion").data, "html.parser")
        token = page.select_one("input[name=csrf_token]")["value"]
        self.assertEqual(client.post("/connexion", data=dict(
            csrf_token=token, login="orga", password=password)).status_code, 303)
        self.assertEqual(client.get("/ajouter_course").status_code, 200)
        self.assertEqual(client.post("/course_ajoutee").status_code, 400)

    def test_membership(self):
        from RankingMotoApp.app.database.store import transaction
        with transaction() as conn:
            conn.exec_driver_sql("INSERT INTO rider(name) VALUES ('René Blanc'),('Rene Blanc')")
        path = "/pilotes/1/gestion"
        self.assertIn(b"Rene Blanc", CLIENT.get(path).data)
        for year in (2024, 2025):
            self.assertEqual(CLIENT.post(path, data=dict(year=year,club=f"MC {year}")).status_code, 303)
        self.assertEqual(CLIENT.get("/api/v1/riders?year=2025&club=MC").json[0]["club"], "MC 2025")
        self.assertEqual(CLIENT.post(path, data=dict(merge=2)).status_code, 400)
        self.assertEqual(CLIENT.post(path, data=dict(merge=2,confirm="yes")).status_code, 303)
        self.assertEqual(CLIENT.get("/pilotes/2/gestion").status_code, 404)
        self.assertEqual(len(CLIENT.get("/api/v1/riders").json), 2)

    def test_errors(self):
        self.assertEqual(self.event(days=32).status_code, 400)
        self.assertEqual(CLIENT.post("/ajouter_championnat", data=dict(
            new_serie_name="<script>", new_serie_year="2026")).status_code, 400)
        self.assertEqual(CLIENT.get("/api/v1/races/999").json["status"], 404)
        self.assertEqual(CLIENT.get("/api/v1/unknown").status_code, 404)
        from unittest.mock import patch
        with patch("RankingMotoApp.app.services.catalog.series", side_effect=RuntimeError("test-only")):
            with self.assertLogs(CLIENT.application.logger, level="ERROR"):
                response = CLIENT.get("/api/v1/series")
            self.assertEqual(response.status_code, 500)
            self.assertNotIn(b"test-only", response.data)

    def test_scoped_import(self):
        from io import BytesIO
        from RankingMotoApp.app.database.store import transaction

        self.event()
        with transaction() as conn:
            conn.exec_driver_sql("INSERT INTO account VALUES(2, 'orga','!',0)")
        client = CLIENT.application.test_client()
        with client.session_transaction() as session:
            session["uid"] = 2
        grant = dict(uid=2, scope="race:1")
        self.assertEqual(client.post("/droits", data=grant).status_code, 403)
        self.assertEqual(CLIENT.post("/droits", data=grant).status_code, 303)
        self.assertIn(b"orga", CLIENT.get("/droits").data)
        html = (b"<table><tr><th>Pos</th><th>No</th><th>Nom</th><th>Tour</th><th>CP</th></tr>"
                b"<tr><td>1</td><td>2</td><td>Test</td><td>1</td><td>12:34</td></tr></table>")
        for status in (303, 409):
            result = client.post("/courses/1/import", data=dict(race_file=(BytesIO(html), "race.html")))
            self.assertEqual(result.status_code, status)
        self.assertEqual(CLIENT.post("/droits", data=dict(grant, action="remove")).status_code, 303)
        self.assertEqual(client.post("/courses/1/import").status_code, 403)
