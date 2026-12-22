# -*- coding: utf-8 -*-
"""Registro de controladores (blueprints) del tablero Olist."""


def registrar_controladores(app):
    from .api import bp as api_bp
    from .vistas import bp as vistas_bp

    app.register_blueprint(vistas_bp)
    app.register_blueprint(api_bp)
