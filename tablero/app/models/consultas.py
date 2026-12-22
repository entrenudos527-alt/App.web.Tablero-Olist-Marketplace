# -*- coding: utf-8 -*-
"""Consultas de solo lectura al esquema estrella de Supabase.

Cada función de negocio recibe una conexión abierta y los filtros opcionales
``anio`` y ``estado``. Todos los valores se pasan como parámetros de psycopg2.
"""
from decimal import Decimal, ROUND_HALF_UP
import math

CERO = Decimal("0")
CIEN = Decimal("100")


def _decimal(valor):
    if valor is None:
        return None
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor))


def _redondear(valor, decimales=2):
    if valor is None:
        return None
    numero = _decimal(valor)
    if numero is None:
        return None
    cuantia = Decimal("1").scaleb(-decimales)
    redondeado = numero.quantize(cuantia, rounding=ROUND_HALF_UP)
    resultado = float(redondeado)
    if not math.isfinite(resultado):
        return None
    return 0.0 if resultado == 0 else resultado


def _parametros(anio, estado):
    return {"anio": anio, "estado": estado}


def obtener_filtros(conexion):
    """Devuelve los años y estados de clientes con ventas disponibles."""
    with conexion.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT df.anio
            FROM estrella.hechos_ventas h
            JOIN estrella.dim_fecha df ON df.fecha = h.fecha
            WHERE df.anio IS NOT NULL
            ORDER BY df.anio
            """
        )
        anios = [int(fila[0]) for fila in cur.fetchall()]

        cur.execute(
            """
            SELECT DISTINCT dc.estado
            FROM estrella.hechos_ventas h
            JOIN estrella.dim_clientes dc ON dc.id_cliente = h.id_cliente
            WHERE dc.estado IS NOT NULL
            ORDER BY dc.estado
            """
        )
        estados = [str(fila[0]) for fila in cur.fetchall()]

    return {"anios": anios, "estados": estados}


def obtener_indicadores(conexion, anio=None, estado=None):
    """Indicadores generales del tablero bajo los filtros opcionales."""
    sql = """
        WITH filtradas AS (
            SELECT h.id_pedido, h.precio, h.flete, dc.id_cliente_unico
            FROM estrella.hechos_ventas h
            JOIN estrella.dim_fecha df ON df.fecha = h.fecha
            JOIN estrella.dim_clientes dc ON dc.id_cliente = h.id_cliente
            WHERE (%(anio)s::integer IS NULL OR df.anio = %(anio)s)
              AND (%(estado)s::text IS NULL OR dc.estado = %(estado)s)
        ),
        ventas AS (
            SELECT COALESCE(SUM(precio), 0) AS ventas,
                   COALESCE(SUM(flete), 0) AS flete,
                   COUNT(DISTINCT id_pedido) AS pedidos,
                   COUNT(DISTINCT id_cliente_unico) AS clientes
            FROM filtradas
        ),
        pedidos AS (
            SELECT DISTINCT id_pedido FROM filtradas
        ),
        resenas AS (
            SELECT AVG(p.calificacion) AS calificacion_promedio
            FROM pedidos pe
            JOIN estrella.dim_pedido p ON p.id_pedido = pe.id_pedido
            WHERE p.calificacion IS NOT NULL
        ),
        entregas AS (
            SELECT 100.0 * COUNT(*) FILTER (WHERE p.entrega_tardia IS TRUE)
                         / NULLIF(COUNT(*), 0) AS porcentaje_tardia
            FROM pedidos pe
            JOIN estrella.dim_pedido p ON p.id_pedido = pe.id_pedido
            WHERE p.dias_entrega IS NOT NULL
        )
        SELECT v.ventas, v.flete, v.pedidos, v.clientes,
               r.calificacion_promedio, e.porcentaje_tardia
        FROM ventas v
        CROSS JOIN resenas r
        CROSS JOIN entregas e
    """
    with conexion.cursor() as cur:
        cur.execute(sql, _parametros(anio, estado))
        fila = cur.fetchone()

    ventas_dec = _decimal(fila[0]) or CERO
    flete_dec = _decimal(fila[1]) or CERO
    pedidos = int(fila[2] or 0)
    clientes = int(fila[3] or 0)
    ticket_dec = (ventas_dec / Decimal(pedidos)) if pedidos else CERO

    return {
        "ventas": _redondear(ventas_dec),
        "flete": _redondear(flete_dec),
        "pedidos": pedidos,
        "ticket_promedio": _redondear(ticket_dec),
        "clientes": clientes,
        "calificacion_promedio": _redondear(fila[4]),
        "porcentaje_entrega_tardia": _redondear(fila[5]),
    }


def obtener_ventas_por_mes(conexion, anio=None, estado=None):
    """Pregunta 1: evolución mensual de ventas y flete."""
    sql = """
        SELECT df.anio, df.mes,
               COALESCE(SUM(h.precio), 0) AS ventas,
               COALESCE(SUM(h.flete), 0) AS flete
        FROM estrella.hechos_ventas h
        JOIN estrella.dim_fecha df ON df.fecha = h.fecha
        JOIN estrella.dim_clientes dc ON dc.id_cliente = h.id_cliente
        WHERE (%(anio)s::integer IS NULL OR df.anio = %(anio)s)
          AND (%(estado)s::text IS NULL OR dc.estado = %(estado)s)
        GROUP BY df.anio, df.mes
        ORDER BY df.anio, df.mes
    """
    with conexion.cursor() as cur:
        cur.execute(sql, _parametros(anio, estado))
        filas = cur.fetchall()

    resultado = []
    for anio_fila, mes_fila, ventas, flete in filas:
        anio_int = int(anio_fila)
        mes_int = int(mes_fila)
        resultado.append(
            {
                "anio": anio_int,
                "mes": mes_int,
                "periodo": f"{anio_int:04d}-{mes_int:02d}",
                "ventas": _redondear(ventas or CERO),
                "flete": _redondear(flete or CERO),
            }
        )
    return resultado


def obtener_categorias(conexion, anio=None, estado=None):
    """Pregunta 2: Pareto de las 10 categorías con más ventas."""
    sql = """
        WITH por_categoria AS (
            SELECT COALESCE(dp.categoria_ingles, dp.categoria, 'sin_categoria') AS categoria,
                   COALESCE(SUM(h.precio), 0) AS ventas
            FROM estrella.hechos_ventas h
            JOIN estrella.dim_fecha df ON df.fecha = h.fecha
            JOIN estrella.dim_clientes dc ON dc.id_cliente = h.id_cliente
            JOIN estrella.dim_productos dp ON dp.id_producto = h.id_producto
            WHERE (%(anio)s::integer IS NULL OR df.anio = %(anio)s)
              AND (%(estado)s::text IS NULL OR dc.estado = %(estado)s)
            GROUP BY COALESCE(dp.categoria_ingles, dp.categoria, 'sin_categoria')
        )
        SELECT categoria,
               ventas,
               SUM(ventas) OVER () AS total_ventas,
               SUM(ventas) OVER (
                   ORDER BY ventas DESC, categoria ASC
                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
               ) AS ventas_acumuladas
        FROM por_categoria
        ORDER BY ventas DESC, categoria ASC
    """
    with conexion.cursor() as cur:
        cur.execute(sql, _parametros(anio, estado))
        filas = cur.fetchall()

    resultado = []
    for categoria, ventas, total_ventas, ventas_acumuladas in filas[:10]:
        ventas_dec = _decimal(ventas) or CERO
        total_dec = _decimal(total_ventas) or CERO
        acumulado_dec = _decimal(ventas_acumuladas) or CERO
        if total_dec > 0:
            porcentaje = ventas_dec * CIEN / total_dec
            porcentaje_acumulado = acumulado_dec * CIEN / total_dec
        else:
            porcentaje = CERO
            porcentaje_acumulado = CERO
        resultado.append(
            {
                "categoria": str(categoria),
                "ventas": _redondear(ventas_dec),
                "porcentaje": _redondear(porcentaje),
                "porcentaje_acumulado": _redondear(porcentaje_acumulado),
            }
        )
    return resultado


def obtener_estados(conexion, anio=None, estado=None):
    """Pregunta 3: 10 estados con más clientes."""
    sql = """
        WITH filtradas AS (
            SELECT h.precio, dc.estado, dc.id_cliente_unico
            FROM estrella.hechos_ventas h
            JOIN estrella.dim_fecha df ON df.fecha = h.fecha
            JOIN estrella.dim_clientes dc ON dc.id_cliente = h.id_cliente
            WHERE (%(anio)s::integer IS NULL OR df.anio = %(anio)s)
              AND (%(estado)s::text IS NULL OR dc.estado = %(estado)s)
        ),
        por_estado AS (
            SELECT estado,
                   COUNT(DISTINCT id_cliente_unico) AS clientes,
                   COALESCE(SUM(precio), 0) AS ventas
            FROM filtradas
            GROUP BY estado
        ),
        total AS (
            SELECT COUNT(DISTINCT id_cliente_unico) AS total_clientes
            FROM filtradas
        )
        SELECT e.estado, e.clientes, e.ventas, t.total_clientes
        FROM por_estado e
        CROSS JOIN total t
        ORDER BY e.clientes DESC, e.ventas DESC, e.estado ASC
        LIMIT 10
    """
    with conexion.cursor() as cur:
        cur.execute(sql, _parametros(anio, estado))
        filas = cur.fetchall()

    resultado = []
    for estado_fila, clientes, ventas, total_clientes in filas:
        clientes_int = int(clientes or 0)
        total_int = int(total_clientes or 0)
        porcentaje = (
            Decimal(clientes_int) * CIEN / Decimal(total_int)
            if total_int > 0
            else CERO
        )
        resultado.append(
            {
                "estado": str(estado_fila),
                "clientes": clientes_int,
                "ventas": _redondear(ventas or CERO),
                "porcentaje": _redondear(porcentaje),
            }
        )
    return resultado


def obtener_pagos(conexion, anio=None, estado=None):
    """Pregunta 4: distribución de pedidos por tipo de pago principal."""
    sql = """
        WITH pedidos_filtrados AS (
            SELECT DISTINCT h.id_pedido
            FROM estrella.hechos_ventas h
            JOIN estrella.dim_fecha df ON df.fecha = h.fecha
            JOIN estrella.dim_clientes dc ON dc.id_cliente = h.id_cliente
            WHERE (%(anio)s::integer IS NULL OR df.anio = %(anio)s)
              AND (%(estado)s::text IS NULL OR dc.estado = %(estado)s)
        ),
        por_tipo AS (
            SELECT p.tipo_pago_principal AS tipo_pago,
                   COUNT(*) AS pedidos
            FROM pedidos_filtrados pf
            JOIN estrella.dim_pedido p ON p.id_pedido = pf.id_pedido
            WHERE p.tipo_pago_principal IS NOT NULL
            GROUP BY p.tipo_pago_principal
        ),
        total AS (
            SELECT COALESCE(SUM(pedidos), 0) AS total_pedidos FROM por_tipo
        )
        SELECT t.tipo_pago, t.pedidos, tot.total_pedidos
        FROM por_tipo t
        CROSS JOIN total tot
        ORDER BY t.pedidos DESC, t.tipo_pago ASC
    """
    with conexion.cursor() as cur:
        cur.execute(sql, _parametros(anio, estado))
        filas = cur.fetchall()

    resultado = []
    for tipo_pago, pedidos, total_pedidos in filas:
        pedidos_int = int(pedidos or 0)
        total_int = int(total_pedidos or 0)
        porcentaje = (
            Decimal(pedidos_int) * CIEN / Decimal(total_int)
            if total_int > 0
            else CERO
        )
        resultado.append(
            {
                "tipo_pago": str(tipo_pago),
                "pedidos": pedidos_int,
                "porcentaje": _redondear(porcentaje),
            }
        )
    return resultado


def obtener_entrega_por_mes(conexion, anio=None, estado=None):
    """Pregunta 5: días promedio de entrega y porcentaje tardío por mes."""
    sql = """
        WITH pedidos_filtrados AS (
            SELECT DISTINCT h.id_pedido, h.fecha
            FROM estrella.hechos_ventas h
            JOIN estrella.dim_fecha df ON df.fecha = h.fecha
            JOIN estrella.dim_clientes dc ON dc.id_cliente = h.id_cliente
            WHERE (%(anio)s::integer IS NULL OR df.anio = %(anio)s)
              AND (%(estado)s::text IS NULL OR dc.estado = %(estado)s)
        ),
        pedidos_validos AS (
            SELECT df.anio, df.mes, p.dias_entrega, p.entrega_tardia
            FROM pedidos_filtrados pf
            JOIN estrella.dim_pedido p ON p.id_pedido = pf.id_pedido
            JOIN estrella.dim_fecha df ON df.fecha = pf.fecha
            WHERE p.dias_entrega IS NOT NULL
        )
        SELECT anio, mes,
               AVG(dias_entrega) AS dias_promedio,
               100.0 * COUNT(*) FILTER (WHERE entrega_tardia IS TRUE)
                     / NULLIF(COUNT(*), 0) AS porcentaje_tardio,
               COUNT(*) AS pedidos_con_entrega
        FROM pedidos_validos
        GROUP BY anio, mes
        ORDER BY anio, mes
    """
    with conexion.cursor() as cur:
        cur.execute(sql, _parametros(anio, estado))
        filas = cur.fetchall()

    resultado = []
    for anio_fila, mes_fila, dias_promedio, porcentaje_tardio, pedidos in filas:
        anio_int = int(anio_fila)
        mes_int = int(mes_fila)
        resultado.append(
            {
                "anio": anio_int,
                "mes": mes_int,
                "periodo": f"{anio_int:04d}-{mes_int:02d}",
                "dias_promedio": _redondear(dias_promedio),
                "porcentaje_tardio": _redondear(porcentaje_tardio),
                "pedidos_con_entrega": int(pedidos or 0),
            }
        )
    return resultado


def obtener_satisfaccion(conexion, anio=None, estado=None):
    """Pregunta 6: distribución de calificaciones y promedio por entrega."""
    sql = """
        WITH pedidos_filtrados AS (
            SELECT DISTINCT h.id_pedido
            FROM estrella.hechos_ventas h
            JOIN estrella.dim_fecha df ON df.fecha = h.fecha
            JOIN estrella.dim_clientes dc ON dc.id_cliente = h.id_cliente
            WHERE (%(anio)s::integer IS NULL OR df.anio = %(anio)s)
              AND (%(estado)s::text IS NULL OR dc.estado = %(estado)s)
        ),
        pedidos_resena AS (
            SELECT p.calificacion, p.dias_entrega, p.entrega_tardia
            FROM pedidos_filtrados pf
            JOIN estrella.dim_pedido p ON p.id_pedido = pf.id_pedido
        ),
        distribucion AS (
            SELECT calificacion, COUNT(*) AS pedidos
            FROM pedidos_resena
            WHERE calificacion IS NOT NULL
            GROUP BY calificacion
        ),
        promedios AS (
            SELECT
                COUNT(calificacion) AS total_resenas,
                AVG(calificacion) FILTER (
                    WHERE dias_entrega IS NOT NULL AND entrega_tardia IS FALSE
                ) AS promedio_a_tiempo,
                AVG(calificacion) FILTER (
                    WHERE dias_entrega IS NOT NULL AND entrega_tardia IS TRUE
                ) AS promedio_tardio
            FROM pedidos_resena
        )
        SELECT g.calificacion,
               COALESCE(d.pedidos, 0) AS pedidos,
               pr.total_resenas,
               pr.promedio_a_tiempo,
               pr.promedio_tardio
        FROM generate_series(1, 5) AS g(calificacion)
        LEFT JOIN distribucion d ON d.calificacion = g.calificacion
        CROSS JOIN promedios pr
        ORDER BY g.calificacion
    """
    with conexion.cursor() as cur:
        cur.execute(sql, _parametros(anio, estado))
        filas = cur.fetchall()

    if not filas:
        return {
            "distribucion": [
                {"calificacion": c, "pedidos": 0, "porcentaje": 0.0}
                for c in range(1, 6)
            ],
            "promedio_a_tiempo": None,
            "promedio_tardio": None,
        }

    total_resenas = int(filas[0][2] or 0)
    distribucion = []
    for calificacion, pedidos, _total, _a_tiempo, _tardio in filas:
        pedidos_int = int(pedidos or 0)
        porcentaje = (
            Decimal(pedidos_int) * CIEN / Decimal(total_resenas)
            if total_resenas > 0
            else CERO
        )
        distribucion.append(
            {
                "calificacion": int(calificacion),
                "pedidos": pedidos_int,
                "porcentaje": _redondear(porcentaje),
            }
        )

    return {
        "distribucion": distribucion,
        "promedio_a_tiempo": _redondear(filas[0][3]),
        "promedio_tardio": _redondear(filas[0][4]),
    }


def obtener_vendedores(conexion, anio=None, estado=None):
    """Pregunta 7: 10 vendedores con más ventas."""
    sql = """
        SELECT dv.id_vendedor,
               dv.ciudad,
               dv.estado,
               COALESCE(SUM(h.precio), 0) AS ventas,
               COUNT(DISTINCT h.id_pedido) AS pedidos
        FROM estrella.hechos_ventas h
        JOIN estrella.dim_fecha df ON df.fecha = h.fecha
        JOIN estrella.dim_clientes dc ON dc.id_cliente = h.id_cliente
        JOIN estrella.dim_vendedores dv ON dv.id_vendedor = h.id_vendedor
        WHERE (%(anio)s::integer IS NULL OR df.anio = %(anio)s)
          AND (%(estado)s::text IS NULL OR dc.estado = %(estado)s)
        GROUP BY dv.id_vendedor, dv.ciudad, dv.estado
        ORDER BY COALESCE(SUM(h.precio), 0) DESC,
                 COUNT(DISTINCT h.id_pedido) DESC,
                 dv.id_vendedor ASC
        LIMIT 10
    """
    with conexion.cursor() as cur:
        cur.execute(sql, _parametros(anio, estado))
        filas = cur.fetchall()

    resultado = []
    for id_vendedor, ciudad, estado_fila, ventas, pedidos in filas:
        resultado.append(
            {
                "id_vendedor": str(id_vendedor),
                "ciudad": str(ciudad) if ciudad is not None else "",
                "estado": str(estado_fila) if estado_fila is not None else "",
                "ventas": _redondear(ventas or CERO),
                "pedidos": int(pedidos or 0),
            }
        )
    return resultado


def verificar_salud(conexion):
    """Comprueba que la conexión a Supabase responde con una lectura mínima."""
    with conexion.cursor() as cur:
        cur.execute("SELECT 1")
        fila = cur.fetchone()
    if not fila or fila[0] != 1:
        raise RuntimeError("La comprobación de salud no devolvió el resultado esperado.")
    return True
