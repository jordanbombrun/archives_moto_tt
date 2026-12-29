from flask import Flask

def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024

    # Importer les vues pour enregistrer les routes
    # from .views import home_view

    # Enregistrement des routes
    with app.app_context():
        from . import routes

    return app