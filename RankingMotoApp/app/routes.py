from .access import allowed
from flask import Blueprint, abort, render_template

from .services import catalog
from .database.store import rows
from .views.race_view import race_added, add_serie

web = Blueprint("web", __name__)
api = Blueprint("api", __name__, url_prefix="/api/v1")


@web.get("/")
def render_home():
    return render_template("home.html", active_page="home")


@api.get("/series")
@web.get("/lister_championnats")
def render_list_all_serie():
    data = catalog.series()
    return data if is_api() else render_template("list_serie.html", series=data, active_page="list_serie")


def is_api():
    from flask import request
    return request.blueprint == "api"


@api.get("/races")
@api.get("/series/<int:serie_id>/races")
@api.get("/riders/<int:rider_id>/races")
@web.get("/lister_courses")
@web.get("/lister_courses/serie_id=<int:serie_id>")
@web.get("/lister_courses/rider_id=<int:rider_id>")
def render_list_all_race(serie_id=None, rider_id=None):
    series = rows("SELECT name FROM serie WHERE id=?", serie_id) if serie_id is not None else []
    riders = rows("SELECT name FROM rider WHERE id=?", rider_id) if rider_id is not None else []
    if (serie_id is not None and not series) or (rider_id is not None and not riders):
        abort(404)
    data = catalog.races(serie_id, rider_id)
    return data if is_api() else render_template(
        "list_race.html", races=data, active_page="list_race",
        serie=series[0] if series else None, rider_name=riders[0]["name"] if riders else None)


@api.get("/races/<int:race_id>")
@api.get("/races/<int:race_id>/riders/<int:rider_id>")
@web.get("/details_courses/course_id=<int:race_id>")
@web.get("/details_courses/course_id=<int:race_id>&rider_id=<int:rider_id>")
def render_race_details(race_id, rider_id=None):
    data = catalog.details(race_id, rider_id)
    if data is None:
        abort(404)
    if is_api():
        return data
    template = "race_details.html" if rider_id is None else "rider_details_on_race.html"
    return render_template(template, **data)


@web.get("/ajouter_course")
def render_form_add_race():
    return render_template("add_race.html", active_page="add_race", series=[s for s in catalog.series() if allowed(series=s["db_id"])],
                           formats=rows("SELECT id db_id,name FROM format"),
                           categories=rows("SELECT id db_id,name FROM category"))


web.add_url_rule("/course_ajoutee", view_func=race_added, methods=["POST"])
web.add_url_rule("/ajouter_championnat", view_func=add_serie, methods=["POST"])


@web.route("/courses/<int:race_id>/temps", methods=["GET", "POST"])
def daily_times(race_id):
    from flask import request, redirect, url_for
    from .services.standings import save

    if not allowed(race=race_id):
        abort(403)
    records = catalog.races(race=race_id)
    if not records or records[0]["days"] < 2:
        abort(404)
    race = records[0]
    if request.method == "POST" and "pid" in request.args:
        pilot = rows("SELECT name FROM participation JOIN rider ON rider.id=rider_id WHERE participation.id=? AND race_id=?", request.args["pid"],race_id)
        if not pilot or request.form["name"] != pilot[0]["name"]:
            abort(400)
    if request.method == "POST":
        save(race, request.form)
        return redirect(url_for("web.render_race_details", race_id=race_id), 303)
    categories = rows("""SELECT c.id,c.name FROM category c JOIN race_category rc ON c.id=rc.category_id
                         WHERE rc.race_id=?""", race_id)
    pilot = {}
    daily = {}
    if "pid" in request.args:
        pid = request.args["pid"]
        found = rows("""SELECT p.number,r.name,p.category_id,o.rank,o.total_ms FROM participation p
                        JOIN rider r ON r.id=p.rider_id LEFT JOIN official_result o ON o.participation_id=p.id
                        WHERE p.race_id=? AND p.id=?""", race_id, pid)
        if not found:
            abort(404)
        pilot = found[0]
        daily = {r["day"]: r for r in rows("SELECT * FROM daily_result WHERE participation_id=?", pid)}
    return render_template("times.html", race=race, categories=categories, pilot=pilot, daily=daily)


@web.get("/pilotes")
@api.get("/riders")
def riders():
    from flask import request
    from .services.clubs import directory
    from .services.validation import integer, label

    year = integer(request.args["year"], 1900, 2100) if request.args.get("year") else None
    club = label(request.args["club"]) if request.args.get("club") else ""
    pilots = directory(club, year)
    return pilots if is_api() else render_template("pilots.html", pilots=pilots, club=club, year=year)


@web.route("/pilotes/<int:rider>/gestion", methods=["GET", "POST"])
def manage(rider):
    from flask import request, redirect
    from .database.store import transaction
    from .services.clubs import similar, merge
    from .services.validation import integer, label

    if not allowed():
        abort(403)
    pilot, matches = similar(rider)
    if request.method == "POST":
        if "merge" in request.form:
            if request.form.get("confirm") != "yes":
                abort(400)
            merge(rider, integer(request.form["merge"]))
        else:
            year = integer(request.form["year"], 1900, 2100)
            club = request.form["club"].strip()
            with transaction() as conn:
                conn.exec_driver_sql("DELETE FROM membership WHERE rider_id=? AND year=?", (rider, year))
                if club:
                    conn.exec_driver_sql("INSERT INTO membership VALUES(?,?,?)", (rider, year, label(club)))
        return redirect(request.path, 303)
    clubs = rows("SELECT year,club FROM membership WHERE rider_id=? ORDER BY year DESC", rider)
    return render_template("manage.html", pilot=pilot, matches=matches, clubs=clubs)


@web.post("/courses/<int:race_id>/import")
def populate_event(race_id):
    from flask import request, redirect, url_for
    from requests import RequestException
    from .services.html_import import source, populate

    if not allowed(race=race_id):
        abort(403)
    try:
        populate(race_id, source(request.form.get("race_url", "").strip(), request.files.get("race_file")))
    except RequestException:
        abort(502)
    except (ValueError, OverflowError):
        abort(400)
    return redirect(url_for("web.render_race_details", race_id=race_id), 303)
