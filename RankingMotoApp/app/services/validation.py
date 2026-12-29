import re
from datetime import date
from werkzeug.exceptions import BadRequest


def label(value, limit=120):
    value = value.strip()
    if not value or len(value) > limit or not value.isprintable() or "<" in value or ">" in value:
        raise BadRequest()
    return value


def integer(value, low=1, high=2147483647):
    if not re.fullmatch("[0-9]{1,10}", str(value)) or not low <= int(value) <= high:
        raise BadRequest()
    return int(value)


def validate_race(form):
    label(form["race_name"])
    label(form["race_location"])
    integer(form["race_serie_id"])
    integer(form["race_format_id"])
    for category in form.getlist("race_category_id"):
        integer(category)
    try:
        start = date.fromisoformat(form["race_date"])
        days = integer(form.get("days", 1), 1, 31)
        if (date.max - start).days < days - 1:
            raise BadRequest()
    except ValueError as exc:
        raise BadRequest() from exc
