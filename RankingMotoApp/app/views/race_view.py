from flask import abort, redirect, request, url_for
from requests import RequestException

from ..database.store import transaction
from ..services.html_import import source, import_race


def race_added():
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
    with transaction() as conn:
        conn.exec_driver_sql("INSERT INTO serie(name,year) VALUES(?,?)",
                             (request.form["new_serie_name"].strip(), request.form["new_serie_year"]))
    return redirect(url_for("web.render_list_all_serie"), 303)
