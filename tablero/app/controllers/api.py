# -*- coding: utf-8 -*-
"""Controlador de las rutas JSON del tablero Olist."""
import logging
import re

from flask import Blueprint, jsonify, request

from ..models import (
    ErrorBaseDatos,
    abrir_conexion,
    obtener_categorias,
    obtener_entrega_por_mes,
    obtener_estados,
    obtener_filtros,
    obtener_indicadores,
    obtener_pagos,
    obtener_satisfaccion,
    obtener_ventas_por_mes,
    obtener_vendedores,
    verificar_salud,
)

bp = Blueprint("api", __name__)
logger = logging.getLogger(__name__)

_ANIO_RE = re.compile(r"^[0-9]{4}$")
_ESTADO_RE = re.compile(r"^[A-Za-z]{2}$")


def _normalizar_anio(valor):
    if valor is None:
        return None, None
    texto = valor.strip()
    if not texto or texto.lower() == "todos":
        return None, None
    if not _ANIO_RE.fullmatch(texto):
        return None, "Parámetro anio inválido."
    return int(texto), None


def _normalizar_estado(valor):
    if valor is None:
        return None, None
    texto = valor.strip()
    if not texto or texto.lower() == "todos":
        return None, None
    if not _ESTADO_RE.fullmatch(texto):
        return None, "Parámetro estado inválido."
    return texto.upper(), None


def _error_json(mensaje, codigo):
    return jsonify({"error": mensaje}), codigo


@bp.get("/api/filtros")
def api_filtros():
    try:
        with abrir_conexion() as conexion:
            filtros = obtener_filtros(conexion)
        return jsonify(filtros), 200
    except ErrorBaseDatos:
        logger.error("Error de base de datos en /api/filtros.")
        return _error_json("No se pudieron obtener los filtros.", 500)
    except Exception:
        logger.error("Error inesperado en /api/filtros.")
        return _error_json("Error interno del tablero.", 500)


@bp.get("/api/datos")
def api_datos():
    anio, error_anio = _normalizar_anio(request.args.get("anio"))
    if error_anio:
        return _error_json(error_anio, 400)

    estado, error_estado = _normalizar_estado(request.args.get("estado"))
    if error_estado:
        return _error_json(error_estado, 400)

    try:
        # Una sola conexión por petición para todas las consultas del tablero.
        with abrir_conexion() as conexion:
            filtros = obtener_filtros(conexion)
            if anio is not None and anio not in filtros["anios"]:
                return _error_json("Parámetro anio inválido.", 400)
            if estado is not None and estado not in filtros["estados"]:
                return _error_json("Parámetro estado inválido.", 400)

            datos = {
                "filtros_aplicados": {"anio": anio, "estado": estado},
                "indicadores": obtener_indicadores(conexion, anio, estado),
                "ventas_por_mes": obtener_ventas_por_mes(conexion, anio, estado),
                "categorias": obtener_categorias(conexion, anio, estado),
                "estados": obtener_estados(conexion, anio, estado),
                "pagos": obtener_pagos(conexion, anio, estado),
                "entrega_por_mes": obtener_entrega_por_mes(conexion, anio, estado),
                "satisfaccion": obtener_satisfaccion(conexion, anio, estado),
                "vendedores": obtener_vendedores(conexion, anio, estado),
            }
        return jsonify(datos), 200
    except ErrorBaseDatos:
        logger.error("Error de base de datos en /api/datos.")
        return _error_json("No se pudieron consultar los datos del tablero.", 500)
    except Exception:
        logger.error("Error inesperado en /api/datos.")
        return _error_json("Error interno del tablero.", 500)


@bp.get("/salud")
def salud():
    try:
        with abrir_conexion() as conexion:
            verificar_salud(conexion)
        return jsonify({"ok": True, "mensaje": "Conexión a Supabase operativa"}), 200
    except Exception:
        logger.error("No se pudo verificar la conexión a Supabase en /salud.")
        return jsonify({"ok": False, "mensaje": "No se pudo conectar a Supabase"}), 503
