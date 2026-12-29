import os
import secrets

import click
from flask import abort, g, request, session, redirect, render_template
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash

from .database.store import rows, transaction


def allowed(race=None, series=None):
    if not g.account:
        return False
    if g.account["admin"]:
        return True
    return bool(rows("""SELECT 1 FROM permission WHERE account_id=? AND
                 (race_id=? OR serie_id=? OR serie_id=(SELECT serie_id FROM race WHERE id=?))""",
                     g.account["id"], race, series, race))


def install(app):
    app.secret_key = app.secret_key or os.getenv("MOTOTT_SECRET") or secrets.token_hex(32)
    app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SECURE=os.getenv("MOTOTT_HTTPS") == "1")
    app.jinja_env.globals["allowed"] = allowed

    @app.before_request
    def load_user():
        found = rows("SELECT id,login,admin FROM account WHERE id=?", session["uid"]) if "uid" in session else []
        g.account = found[0] if found else None
        if request.endpoint in ("web.render_form_add_race", "web.race_added", "web.add_serie") and not g.account:
            abort(401)

    CSRFProtect(app)

    @app.route("/connexion", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return render_template("login.html")
        accounts = rows("SELECT * FROM account WHERE login=?", request.form["login"][:80])
        password = request.form["password"]
        if not accounts or len(password) > 256 or not check_password_hash(accounts[0]["password_hash"], password):
            abort(401)
        session.clear()
        session["uid"] = accounts[0]["id"]
        return redirect("/", 303)

    @app.post("/deconnexion")
    def logout():
        session.clear()
        return redirect("/", 303)

    @app.cli.command("account")
    @click.argument("login")
    @click.option("--admin", is_flag=True)
    @click.password_option()
    def account(login, admin, password):
        if not 12 <= len(password) <= 256 or not 1 <= len(login.strip()) <= 80:
            raise click.UsageError("Identifiant de 1 à 80 caractères, mot de passe de 12 à 256 caractères.")
        with transaction() as conn:
            conn.exec_driver_sql("INSERT INTO account(login,password_hash,admin) VALUES(?,?,?)",
                                 (login.strip(), generate_password_hash(password), int(admin)))

    @app.cli.command("grant")
    @click.argument("login")
    @click.option("--race", type=int)
    @click.option("--series", type=int)
    @click.option("--revoke", is_flag=True)
    def grant(login, race, series, revoke):
        user = rows("SELECT id FROM account WHERE login=? AND admin=0", login)
        if not user or (race is None) == (series is None):
            raise click.UsageError("Choisir un organisateur et une course ou une série.")
        set_permission(user[0]["id"], race, series, revoke)

    app.add_url_rule("/droits", view_func=permissions, methods=["GET", "POST"])


def set_permission(uid, race, series, revoke):
    args = (uid, race, series)
    with transaction() as conn:
        conn.exec_driver_sql("DELETE FROM permission WHERE account_id=? AND race_id IS ? AND serie_id IS ?", args)
        if not revoke:
            conn.exec_driver_sql("INSERT INTO permission(account_id,race_id,serie_id) VALUES(?,?,?)", args)


def permissions():
    from .services.validation import integer

    if not allowed():
        abort(403)
    users = rows("SELECT id,login FROM account WHERE admin=0")
    if request.method == "POST":
        uid = integer(request.form["uid"])
        if not any(user["id"] == uid for user in users):
            abort(400)
        kind, _, key = request.form["scope"].partition(":")
        if kind not in ("race", "series"):
            abort(400)
        target = integer(key)
        set_permission(uid, target if kind == "race" else None, target if kind == "series" else None,
                       request.form.get("action") == "remove")
        return redirect(request.path, 303)
    grants = rows("""SELECT a.login,p.account_id,p.race_id,p.serie_id,r.name race,r.date,s.name series,s.year
                     FROM permission p JOIN account a ON a.id=p.account_id
                     LEFT JOIN race r ON r.id=p.race_id LEFT JOIN serie s ON s.id=p.serie_id""")
    return render_template("permissions.html", users=users, grants=grants,
                           races=rows("SELECT id,name,date FROM race ORDER BY date DESC"),
                           series=rows("SELECT id,name,year FROM serie ORDER BY year DESC"))
