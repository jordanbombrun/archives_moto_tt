from ..services.validation import label, integer, validate_race
from ..access import allowed
from flask import abort, redirect, request, url_for
from requests import RequestException

from ..database.store import transaction
from ..services.html_import import source, import_race


def race_added():
    validate_race(request.form)
    if not allowed(series=request.form.get("race_serie_id")):
        abort(403)
    url = request.form.get("race_url", "").strip()
    upload = request.files.get("race_file")
    try:
        data = source(url, upload) if url or upload else None
        race_id = import_race(request.form, data)
    except RequestException:
        abort(502)
    except (ValueError, OverflowError):
        abort(400)
    return redirect(url_for("web.render_race_details", race_id=race_id), 303)


def add_serie():
    if not allowed():
        abort(403)
    with transaction() as conn:
        conn.exec_driver_sql("INSERT INTO serie(name,year) VALUES(?,?)",
                             (label(request.form["new_serie_name"]), integer(request.form["new_serie_year"], 1900, 2100)))
    return redirect(url_for("web.render_list_all_serie"), 303)
