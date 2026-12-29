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
