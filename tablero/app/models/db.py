# -*- coding: utf-8 -*-
"""Conexión de solo lectura a Supabase (PostgreSQL) para el tablero Olist."""
from contextlib import contextmanager
import os
from pathlib import Path

import psycopg2
from psycopg2.extensions import parse_dsn
from dotenv import load_dotenv

# tablero/app/models/db.py -> la raíz del proyecto es tres niveles arriba.
RAIZ_PROYECTO = Path(__file__).resolve().parents[3]
ENV_LOCAL = RAIZ_PROYECTO / ".env"
MARCADOR = "PEGUE_AQUI_SU_CADENA"


class ErrorBaseDatos(Exception):
    """Error controlado de configuración, conexión o consulta a Supabase."""


def _parametros_conexion():
    """Lee DATABASE_URL del entorno o del .env local y fuerza sslmode=require."""
    if ENV_LOCAL.exists():
        # En Vercel la variable llega del entorno y no debe sobrescribirse.
        load_dotenv(ENV_LOCAL, override=False)

    url = (os.getenv("DATABASE_URL") or "").strip()
    if not url or url == MARCADOR:
        raise ErrorBaseDatos("La variable DATABASE_URL no está configurada.")

    try:
        parametros = parse_dsn(url)
    except Exception:
        raise ErrorBaseDatos("DATABASE_URL no tiene un formato válido.") from None

    parametros["sslmode"] = "require"
    return parametros


@contextmanager
def abrir_conexion():
    """Abre una conexión con Supabase y la cierra siempre al terminar."""
    parametros = _parametros_conexion()
    conexion = None
    try:
        conexion = psycopg2.connect(**parametros)
        yield conexion
    except psycopg2.Error:
        # Se oculta el detalle para no filtrar la cadena de conexión ni la contraseña.
        raise ErrorBaseDatos("No se pudo conectar o consultar Supabase.") from None
    finally:
        if conexion is not None:
            try:
                conexion.close()
            except Exception:
                pass
