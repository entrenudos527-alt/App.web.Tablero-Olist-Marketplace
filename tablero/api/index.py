# -*- coding: utf-8 -*-
"""Punto de entrada de Vercel para el tablero analítico Olist."""
import sys
from pathlib import Path

RAIZ_TABLERO = Path(__file__).resolve().parent.parent
if str(RAIZ_TABLERO) not in sys.path:
    sys.path.insert(0, str(RAIZ_TABLERO))

from app import create_app  # noqa: E402

app = create_app()
