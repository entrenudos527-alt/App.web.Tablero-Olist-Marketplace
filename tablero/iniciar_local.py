# -*- coding: utf-8 -*-
"""Arranque local del tablero analítico Olist en http://localhost:5000."""
import sys
from pathlib import Path

RAIZ_TABLERO = Path(__file__).resolve().parent
if str(RAIZ_TABLERO) not in sys.path:
    sys.path.insert(0, str(RAIZ_TABLERO))

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    print("Tablero analítico Olist disponible en http://localhost:5000", flush=True)
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
