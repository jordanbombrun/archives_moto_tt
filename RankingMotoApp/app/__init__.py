from flask import Flask


def create_app(config=None):
    from .routes import web, api

    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=6 * 1024 * 1024)
    app.config.update(config or {})
    app.register_blueprint(web)
    app.register_blueprint(api)
    return app
