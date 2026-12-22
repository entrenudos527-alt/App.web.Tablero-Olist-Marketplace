# -*- coding: utf-8 -*-
"""Controlador de la página principal del tablero."""
from flask import Blueprint, render_template

bp = Blueprint("vistas", __name__)


@bp.get("/")
def inicio():
    return render_template("tablero.html")
