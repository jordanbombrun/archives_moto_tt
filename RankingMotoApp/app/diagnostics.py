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
