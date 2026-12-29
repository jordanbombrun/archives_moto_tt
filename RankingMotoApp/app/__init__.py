from flask_bootstrap import Bootstrap5
from flask import Flask


def create_app(config=None):
    from .routes import web, api
    from . import diagnostics

    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=6 * 1024 * 1024)
    app.config.update(config or {})
    app.config["BOOTSTRAP_SERVE_LOCAL"] = True
    Bootstrap5(app)
    app.register_blueprint(web)
    app.register_blueprint(api)
    from . import access
    access.install(app)
    diagnostics.configure(app)
    return app
