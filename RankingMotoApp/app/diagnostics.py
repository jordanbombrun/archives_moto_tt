import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure(app):
    if not app.testing and not any(isinstance(h, RotatingFileHandler) for h in app.logger.handlers):
        folder = Path(app.instance_path)
        folder.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(folder / "motott.log", maxBytes=2_000_000,
                                      backupCount=3, encoding="utf-8", delay=True)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)

    from flask import request, session

    @app.after_request
    def audit(response):
        if request.method == "POST" or response.status_code >= 400:
            app.logger.log(logging.WARNING if response.status_code >= 400 else logging.INFO,
                           "route=%s status=%s account=%s", request.endpoint,
                           response.status_code, session.get("uid"))
        return response

    from werkzeug.exceptions import HTTPException
    from flask import render_template
    from sqlite3 import IntegrityError
    from sqlalchemy.exc import IntegrityError as SQLConflict

    @app.errorhandler(Exception)
    def report(error):
        if isinstance(error, HTTPException):
            status = error.code
        elif isinstance(error, (IntegrityError, SQLConflict)):
            status = 409
        else:
            app.logger.exception("Échec du traitement %s", request.endpoint)
            status = 500
        message = {
            400: "Données invalides ou formulaire expiré.", 401: "Connexion requise.",
            403: "Accès refusé.", 404: "Ressource introuvable.",
            409: "Conflit avec des données existantes.", 413: "Fichier trop volumineux.",
            502: "Source MotoTT indisponible.", 500: "Erreur interne.",
        }.get(status, "Requête impossible.")
        response = error.get_response() if isinstance(error, HTTPException) else app.response_class(status=status)
        if request.path.startswith("/api/"):
            response.set_data(app.json.dumps({"error": message, "status": status}))
            response.mimetype = "application/json"
        else:
            response.set_data(render_template("error.html", status=status, message=message))
        return response
