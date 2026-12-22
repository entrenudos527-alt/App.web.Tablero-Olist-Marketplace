# -*- coding: utf-8 -*-
"""Fábrica de la aplicación Flask del tablero analítico Olist."""
from pathlib import Path

from flask import Flask


def create_app():
    raiz_app = Path(__file__).resolve().parent
    app = Flask(
        __name__,
        template_folder=str(raiz_app / "views" / "templates"),
        static_folder=str(raiz_app / "static"),
        static_url_path="/static",
    )
    app.json.ensure_ascii = False

    from .controllers import registrar_controladores

    registrar_controladores(app)
    return app
