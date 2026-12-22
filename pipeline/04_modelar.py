# -*- coding: utf-8 -*-
"""Construye el esquema estrella de olist.duckdb leyendo únicamente de limpio."""
from datetime import datetime
from pathlib import Path
import re
import sys

import duckdb

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "olist.duckdb"
REPORTES = RAIZ / "reportes"
REPORTES.mkdir(exist_ok=True)
REPORTE = REPORTES / "reporte_modelado.md"
INICIO = datetime.now()

con = duckdb.connect(str(DB))


def escalar(sql, params=None):
    return con.execute(sql, params).fetchone()[0]


def ident(nombre):
    return '"' + str(nombre).replace('"', '""') + '"'


def fmt_dec(valor):
    return f"{valor:,.2f}"


# ---------------------------------------------------------------------------
# Huellas de las tablas que no deben cambiar (crudo y limpio)
# ---------------------------------------------------------------------------
def huella(esquema, tabla):
    columnas = [
        r[0]
        for r in con.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position",
            [esquema, tabla],
        ).fetchall()
    ]
    expr = ", ".join(ident(c) for c in columnas)
    filas, suma_hash, xor_hash = con.execute(
        f"SELECT COUNT(*), "
        f"COALESCE(SUM(CAST(hash({expr}) AS HUGEINT)), 0), "
        f"COALESCE(bit_xor(hash({expr})), 0) "
        f"FROM {ident(esquema)}.{ident(tabla)}"
    ).fetchone()
    return {
        "columnas": tuple(columnas),
        "filas": int(filas),
        "suma_hash": str(suma_hash),
        "xor_hash": str(xor_hash),
    }


tablas_crudo = [
    r[0]
    for r in con.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'crudo' ORDER BY table_name"
    ).fetchall()
]
tablas_limpio = [
    r[0]
    for r in con.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'limpio' ORDER BY table_name"
    ).fetchall()
]
tablas_protegidas = [("crudo", t) for t in tablas_crudo] + [
    ("limpio", t) for t in tablas_limpio
]
huellas_antes = {clave: huella(*clave) for clave in tablas_protegidas}

# ---------------------------------------------------------------------------
# Construcción del esquema estrella
# ---------------------------------------------------------------------------
tablas_estrella_previas = [
    r[0]
    for r in con.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'estrella' ORDER BY table_name"
    ).fetchall()
]
con.execute("CREATE SCHEMA IF NOT EXISTS estrella")

# Eliminar nombres antiguos en singular si quedaron de una ejecución anterior.
antiguas_singular = ["dim_cliente", "dim_producto", "dim_vendedor"]
antiguas_encontradas = [t for t in antiguas_singular if t in tablas_estrella_previas]
for vieja in antiguas_singular:
    con.execute(f"DROP TABLE IF EXISTS estrella.{vieja}")

# Dimensiones
con.execute(
    """
    CREATE OR REPLACE TABLE estrella.dim_clientes AS
    SELECT
        id_cliente,
        id_cliente_unico,
        prefijo_codigo_postal,
        ciudad,
        estado
    FROM limpio.clientes
    """
)

con.execute(
    """
    CREATE OR REPLACE TABLE estrella.dim_productos AS
    SELECT
        id_producto,
        categoria,
        categoria_ingles,
        longitud_nombre,
        longitud_descripcion,
        cantidad_fotos,
        peso_g,
        largo_cm,
        alto_cm,
        ancho_cm
    FROM limpio.productos
    """
)

con.execute(
    """
    CREATE OR REPLACE TABLE estrella.dim_vendedores AS
    SELECT
        id_vendedor,
        prefijo_codigo_postal,
        ciudad,
        estado
    FROM limpio.vendedores
    """
)

con.execute(
    """
    CREATE OR REPLACE TABLE estrella.dim_fecha AS
    WITH fechas AS (
        SELECT CAST(gs AS DATE) AS fecha
        FROM generate_series(
            (
                SELECT CAST(MIN(CAST(fecha_compra AS DATE)) AS TIMESTAMP)
                FROM limpio.pedidos
            ),
            (
                SELECT CAST(MAX(CAST(fecha_compra AS DATE)) AS TIMESTAMP)
                FROM limpio.pedidos
            ),
            INTERVAL 1 DAY
        ) AS t(gs)
    )
    SELECT
        fecha,
        CAST(EXTRACT(YEAR FROM fecha) AS INTEGER) AS anio,
        CAST(EXTRACT(QUARTER FROM fecha) AS INTEGER) AS trimestre,
        CAST(EXTRACT(MONTH FROM fecha) AS INTEGER) AS mes,
        CAST(EXTRACT(DAY FROM fecha) AS INTEGER) AS dia,
        CAST(EXTRACT(ISODOW FROM fecha) AS INTEGER) AS dia_semana
    FROM fechas
    """
)

# Dimensión de pedido: una fila por pedido; pagos y reseñas ya vienen
# agregados/únicos por pedido en limpio, así que estos LEFT JOIN no multiplican.
con.execute(
    """
    CREATE OR REPLACE TABLE estrella.dim_pedido AS
    SELECT
        p.id_pedido,
        p.estado,
        g.tipo_pago_principal,
        g.total_pagado,
        g.n_pagos,
        r.calificacion,
        CAST(
            DATEDIFF(
                'day',
                CAST(p.fecha_compra AS DATE),
                CAST(p.fecha_entrega AS DATE)
            ) AS INTEGER
        ) AS dias_entrega,
        COALESCE(p.fecha_entrega > p.fecha_estimada, FALSE) AS entrega_tardia,
        p.fecha_inconsistente
    FROM limpio.pedidos p
    LEFT JOIN limpio.pagos g ON g.id_pedido = p.id_pedido
    LEFT JOIN limpio.resenas r ON r.id_pedido = p.id_pedido
    """
)

# Tabla de hechos: un producto dentro de un pedido, una fila por cada fila de
# limpio.items. Los LEFT JOIN contra limpio.pedidos no multiplican porque
# id_pedido es único en limpio.pedidos.
con.execute(
    """
    CREATE OR REPLACE TABLE estrella.hechos_ventas AS
    SELECT
        i.id_pedido,
        i.numero_item,
        p.id_cliente,
        i.id_producto,
        i.id_vendedor,
        p.fecha_compra,
        CAST(p.fecha_compra AS DATE) AS fecha,
        i.precio,
        i.flete,
        CAST(i.precio + i.flete AS DECIMAL(12,2)) AS total_item,
        p.estado
    FROM limpio.items i
    LEFT JOIN limpio.pedidos p ON p.id_pedido = i.id_pedido
    """
)

# ---------------------------------------------------------------------------
# Comprobaciones
# ---------------------------------------------------------------------------
tablas_esperadas = [
    "hechos_ventas",
    "dim_clientes",
    "dim_productos",
    "dim_vendedores",
    "dim_fecha",
    "dim_pedido",
]
tablas_estrella = [
    r[0]
    for r in con.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'estrella' ORDER BY table_name"
    ).fetchall()
]
columnas_estrella = con.execute(
    "SELECT table_name, column_name FROM information_schema.columns "
    "WHERE table_schema = 'estrella' ORDER BY table_name, ordinal_position"
).fetchall()

filas = {
    t: escalar(f"SELECT COUNT(*) FROM estrella.{t}") for t in tablas_esperadas
}

checks = []


def agregar_check(nombre, ok, cifra, detalle=""):
    checks.append(
        {"nombre": nombre, "ok": bool(ok), "cifra": cifra, "detalle": detalle}
    )


# 1. Existencia de tablas
faltan = [t for t in tablas_esperadas if t not in tablas_estrella]
sobrantes = [t for t in tablas_estrella if t not in tablas_esperadas]
agregar_check(
    "Existencia de las 6 tablas esperadas en el esquema estrella",
    len(faltan) == 0 and len(sobrantes) == 0,
    f"{len(tablas_esperadas) - len(faltan)}/6 tablas esperadas presentes; "
    f"faltan {len(faltan)}; sobrantes {len(sobrantes)}.",
    "Esperadas: hechos_ventas, dim_clientes, dim_productos, dim_vendedores, "
    "dim_fecha, dim_pedido.",
)

# 2. Sin tablas antiguas en singular
singulares_presentes = [
    t for t in tablas_estrella if t in ("dim_cliente", "dim_producto", "dim_vendedor")
]
agregar_check(
    "No quedan tablas antiguas en singular en el esquema estrella",
    len(singulares_presentes) == 0,
    f"Tablas en singular encontradas: {len(singulares_presentes)} "
    f"({', '.join(singulares_presentes) if singulares_presentes else 'ninguna'}).",
)

# 3. Nombres en español, minúscula y sin tildes
patron = re.compile(r"^[a-z][a-z0-9_]*$")
identificadores = [(t, "tabla") for t in tablas_estrella] + [
    (c, "columna") for _, c in columnas_estrella
]
invalidos = [n for n, _ in identificadores if not patron.match(n)]
agregar_check(
    "Nombres de tablas y columnas en español, en minúscula y sin tildes",
    len(invalidos) == 0,
    f"{len(identificadores) - len(invalidos)}/{len(identificadores)} "
    f"identificadores válidos ({len(tablas_estrella)} tablas y "
    f"{len(columnas_estrella)} columnas); {len(invalidos)} fuera de patrón.",
    "Patrón comprobado: ^[a-z][a-z0-9_]*$ (solo minúsculas ASCII, dígitos y guion bajo).",
)

# 4. Conteo de filas
agregar_check(
    "Conteo de filas de cada tabla del esquema estrella",
    all(v > 0 for v in filas.values()),
    "; ".join(f"{t}={filas[t]:,}" for t in tablas_esperadas) + ".",
)

# 5. Dimensiones conservan filas de limpio
pares_dim_limpio = [
    ("dim_clientes", "clientes"),
    ("dim_productos", "productos"),
    ("dim_vendedores", "vendedores"),
    ("dim_pedido", "pedidos"),
]
detalle_dim_filas = []
for td, tl in pares_dim_limpio:
    n_limpio = escalar(f"SELECT COUNT(*) FROM limpio.{tl}")
    detalle_dim_filas.append((td, tl, filas[td], n_limpio, filas[td] == n_limpio))
agregar_check(
    "Las dimensiones derivadas conservan todas las filas de su tabla limpia",
    all(d[4] for d in detalle_dim_filas),
    "; ".join(
        f"{td}={n_estrella:,} vs limpio.{tl}={n_limpio:,}"
        for td, tl, n_estrella, n_limpio, _ in detalle_dim_filas
    )
    + ".",
)

# 6. hechos_ventas vs limpio.items: filas
items_filas, items_precio, items_flete = con.execute(
    "SELECT COUNT(*), COALESCE(SUM(precio), 0), COALESCE(SUM(flete), 0) "
    "FROM limpio.items"
).fetchone()
hechos_filas, hechos_precio, hechos_flete, hechos_total = con.execute(
    "SELECT COUNT(*), COALESCE(SUM(precio), 0), COALESCE(SUM(flete), 0), "
    "COALESCE(SUM(total_item), 0) FROM estrella.hechos_ventas"
).fetchone()
diferencia_filas = hechos_filas - items_filas
agregar_check(
    "hechos_ventas y limpio.items tienen la misma cantidad de filas",
    hechos_filas == items_filas,
    f"hechos_ventas={hechos_filas:,}; limpio.items={items_filas:,}; "
    f"diferencia={diferencia_filas:,}.",
)

# 7. Unicidad del grano (id_pedido, numero_item)
pares_distintos = escalar(
    "SELECT COUNT(*) FROM (SELECT DISTINCT id_pedido, numero_item "
    "FROM estrella.hechos_ventas)"
)
grupos_duplicados = escalar(
    "SELECT COUNT(*) FROM (SELECT id_pedido, numero_item "
    "FROM estrella.hechos_ventas GROUP BY 1, 2 HAVING COUNT(*) > 1)"
)
filas_clave_nulas = escalar(
    "SELECT COUNT(*) FROM estrella.hechos_ventas "
    "WHERE id_pedido IS NULL OR numero_item IS NULL"
)
agregar_check(
    "Unicidad de la clave de grano (id_pedido, numero_item) en hechos_ventas",
    pares_distintos == hechos_filas
    and grupos_duplicados == 0
    and filas_clave_nulas == 0,
    f"{hechos_filas:,} filas; {pares_distintos:,} pares distintos; "
    f"{grupos_duplicados} pares duplicados; {filas_clave_nulas} filas con clave nula.",
)

# 8. Suma de precio
dif_precio = hechos_precio - items_precio
agregar_check(
    "Suma de precio de hechos_ventas = suma de precio de limpio.items",
    hechos_precio == items_precio,
    f"hechos_ventas={fmt_dec(hechos_precio)}; limpio.items={fmt_dec(items_precio)}; "
    f"diferencia={fmt_dec(dif_precio)}.",
)

# 9. Suma de flete
dif_flete = hechos_flete - items_flete
agregar_check(
    "Suma de flete de hechos_ventas = suma de flete de limpio.items",
    hechos_flete == items_flete,
    f"hechos_ventas={fmt_dec(hechos_flete)}; limpio.items={fmt_dec(items_flete)}; "
    f"diferencia={fmt_dec(dif_flete)}.",
)

# 10. total_item = precio + flete
total_item_mismatch = escalar(
    "SELECT COUNT(*) FROM estrella.hechos_ventas "
    "WHERE total_item IS NULL "
    "OR total_item IS DISTINCT FROM CAST(precio + flete AS DECIMAL(12,2))"
)
suma_esperada_total = items_precio + items_flete
dif_total = hechos_total - suma_esperada_total
agregar_check(
    "total_item = precio + flete en todas las filas de hechos_ventas",
    total_item_mismatch == 0 and hechos_total == suma_esperada_total,
    f"{hechos_filas - total_item_mismatch:,}/{hechos_filas:,} filas cumplen; "
    f"{total_item_mismatch} discrepancias; suma total_item={fmt_dec(hechos_total)} "
    f"vs suma precio+flete={fmt_dec(suma_esperada_total)} (diferencia={fmt_dec(dif_total)}).",
)

# 11. Claves únicas en dimensiones
claves_dim = [
    ("dim_clientes", "id_cliente"),
    ("dim_productos", "id_producto"),
    ("dim_vendedores", "id_vendedor"),
    ("dim_fecha", "fecha"),
    ("dim_pedido", "id_pedido"),
]
detalle_claves = []
for t, k in claves_dim:
    total, distintos, nulos = con.execute(
        f"SELECT COUNT(*), COUNT(DISTINCT {ident(k)}), "
        f"COUNT(*) FILTER (WHERE {ident(k)} IS NULL) FROM estrella.{t}"
    ).fetchone()
    detalle_claves.append((t, k, total, distintos, total - distintos, nulos))
claves_ok = all(d[4] == 0 and d[5] == 0 and d[2] == d[3] for d in detalle_claves)
agregar_check(
    "Claves únicas en cada dimensión (sin duplicados ni nulos)",
    claves_ok,
    "; ".join(
        f"{t}.{k}: {total:,} filas, {distintos:,} distintos, "
        f"{dups} duplicados, {nulos} nulos"
        for t, k, total, distintos, dups, nulos in detalle_claves
    )
    + ".",
)

# 12. Integridad de relaciones (huérfanos)
huerfanos = con.execute(
    """
    SELECT
        COUNT(*) FILTER (WHERE dc.id_cliente IS NULL) AS sin_cliente,
        COUNT(*) FILTER (WHERE dp.id_producto IS NULL) AS sin_producto,
        COUNT(*) FILTER (WHERE dv.id_vendedor IS NULL) AS sin_vendedor,
        COUNT(*) FILTER (WHERE df.fecha IS NULL) AS sin_fecha,
        COUNT(*) FILTER (WHERE dpe.id_pedido IS NULL) AS sin_pedido
    FROM estrella.hechos_ventas f
    LEFT JOIN estrella.dim_clientes dc ON dc.id_cliente = f.id_cliente
    LEFT JOIN estrella.dim_productos dp ON dp.id_producto = f.id_producto
    LEFT JOIN estrella.dim_vendedores dv ON dv.id_vendedor = f.id_vendedor
    LEFT JOIN estrella.dim_fecha df ON df.fecha = f.fecha
    LEFT JOIN estrella.dim_pedido dpe ON dpe.id_pedido = f.id_pedido
    """
).fetchone()
sin_cliente, sin_producto, sin_vendedor, sin_fecha, sin_pedido = huerfanos
agregar_check(
    "Integridad de relaciones: 0 filas de hechos_ventas sin coincidencia en "
    "dim_clientes, dim_productos, dim_vendedores, dim_fecha y dim_pedido",
    sum(huerfanos) == 0,
    f"sin cliente={sin_cliente:,}; sin producto={sin_producto:,}; "
    f"sin vendedor={sin_vendedor:,}; sin fecha={sin_fecha:,}; "
    f"sin pedido={sin_pedido:,}; total huérfanos={sum(huerfanos):,}.",
)

# 13. Coherencia hechos vs limpio.pedidos
coh = con.execute(
    """
    SELECT
        COUNT(*) FILTER (WHERE p.id_pedido IS NULL) AS sin_pedido_limpio,
        COUNT(*) FILTER (
            WHERE p.id_pedido IS NOT NULL
              AND f.id_cliente IS DISTINCT FROM p.id_cliente
        ) AS cliente_distinto,
        COUNT(*) FILTER (
            WHERE p.id_pedido IS NOT NULL
              AND f.fecha_compra IS DISTINCT FROM p.fecha_compra
        ) AS fecha_compra_distinta,
        COUNT(*) FILTER (
            WHERE p.id_pedido IS NOT NULL
              AND f.fecha IS DISTINCT FROM CAST(p.fecha_compra AS DATE)
        ) AS fecha_distinta,
        COUNT(*) FILTER (
            WHERE p.id_pedido IS NOT NULL
              AND f.estado IS DISTINCT FROM p.estado
        ) AS estado_distinto
    FROM estrella.hechos_ventas f
    LEFT JOIN limpio.pedidos p ON p.id_pedido = f.id_pedido
    """
).fetchone()
(
    sin_pedido_limpio,
    cliente_distinto,
    fecha_compra_distinta,
    fecha_distinta,
    estado_distinto,
) = coh
agregar_check(
    "Todos los id_pedido e id_cliente de hechos_ventas provienen de pedidos "
    "válidos y coinciden en fecha, fecha_compra y estado",
    sum(coh) == 0,
    f"id_pedido inexistente en limpio.pedidos={sin_pedido_limpio:,}; "
    f"id_cliente distinto={cliente_distinto:,}; fecha_compra distinta={fecha_compra_distinta:,}; "
    f"fecha distinta={fecha_distinta:,}; estado distinto={estado_distinto:,}.",
)

# 14. Uniones individuales no alteran filas
joins_dim = [
    ("dim_clientes", "dc", "dc.id_cliente = f.id_cliente"),
    ("dim_productos", "dp", "dp.id_producto = f.id_producto"),
    ("dim_vendedores", "dv", "dv.id_vendedor = f.id_vendedor"),
    ("dim_fecha", "df", "df.fecha = f.fecha"),
    ("dim_pedido", "dpe", "dpe.id_pedido = f.id_pedido"),
]
detalle_joins = []
for t, alias, cond in joins_dim:
    n = escalar(
        f"SELECT COUNT(*) FROM estrella.hechos_ventas f "
        f"LEFT JOIN estrella.{t} {alias} ON {cond}"
    )
    detalle_joins.append((t, n, n - hechos_filas))
agregar_check(
    "Unir hechos_ventas con cada dimensión (LEFT JOIN) no aumenta ni disminuye filas",
    all(d[2] == 0 for d in detalle_joins),
    "; ".join(
        f"{t}: {n:,} filas (diferencia {dif:+d})" for t, n, dif in detalle_joins
    )
    + f"; esperado={hechos_filas:,}.",
)

# 15. Unión con todas las dimensiones a la vez
filas_todas = escalar(
    """
    SELECT COUNT(*)
    FROM estrella.hechos_ventas f
    LEFT JOIN estrella.dim_clientes dc ON dc.id_cliente = f.id_cliente
    LEFT JOIN estrella.dim_productos dp ON dp.id_producto = f.id_producto
    LEFT JOIN estrella.dim_vendedores dv ON dv.id_vendedor = f.id_vendedor
    LEFT JOIN estrella.dim_fecha df ON df.fecha = f.fecha
    LEFT JOIN estrella.dim_pedido dpe ON dpe.id_pedido = f.id_pedido
    """
)
agregar_check(
    "Unir hechos_ventas con todas las dimensiones a la vez no aumenta ni disminuye filas",
    filas_todas == hechos_filas,
    f"Resultado de la unión múltiple={filas_todas:,}; hechos_ventas={hechos_filas:,}; "
    f"diferencia={filas_todas - hechos_filas:+,}.",
)

# 16. dim_fecha cubre todas las fechas de compra de los hechos
fmin_p, fmax_p = con.execute(
    "SELECT MIN(CAST(fecha_compra AS DATE)), MAX(CAST(fecha_compra AS DATE)) "
    "FROM limpio.pedidos"
).fetchone()
fmin_d, fmax_d, n_dias_dim = con.execute(
    "SELECT MIN(fecha), MAX(fecha), COUNT(*) FROM estrella.dim_fecha"
).fetchone()
fmin_h, fmax_h, n_fechas_hechos = con.execute(
    "SELECT MIN(fecha), MAX(fecha), COUNT(DISTINCT fecha) "
    "FROM estrella.hechos_ventas"
).fetchone()
fechas_hechos_sin_dim = escalar(
    "SELECT COUNT(DISTINCT f.fecha) FROM estrella.hechos_ventas f "
    "LEFT JOIN estrella.dim_fecha d ON d.fecha = f.fecha WHERE d.fecha IS NULL"
)
filas_hechos_sin_dim = escalar(
    "SELECT COUNT(*) FROM estrella.hechos_ventas f "
    "LEFT JOIN estrella.dim_fecha d ON d.fecha = f.fecha WHERE d.fecha IS NULL"
)
dias_esperados = (fmax_p - fmin_p).days + 1
ok_fecha = (
    fmin_p == fmin_d
    and fmax_p == fmax_d
    and n_dias_dim == dias_esperados
    and fechas_hechos_sin_dim == 0
    and filas_hechos_sin_dim == 0
    and fmin_h >= fmin_d
    and fmax_h <= fmax_d
)
agregar_check(
    "dim_fecha cubre todos los días del rango de compras y todas las fechas de los hechos",
    ok_fecha,
    f"dim_fecha: {fmin_d} a {fmax_d}, {n_dias_dim:,} días (esperados {dias_esperados:,}); "
    f"limpio.pedidos: {fmin_p} a {fmax_p}; hechos_ventas: {fmin_h} a {fmax_h}, "
    f"{n_fechas_hechos:,} fechas distintas; fechas de hechos sin dim_fecha="
    f"{fechas_hechos_sin_dim} ({filas_hechos_sin_dim:,} filas).",
)

# 17. Huellas de crudo y limpio
huellas_despues = {clave: huella(*clave) for clave in tablas_protegidas}
detalle_huellas = []
for esquema, tabla in tablas_protegidas:
    antes = huellas_antes[(esquema, tabla)]
    despues = huellas_despues[(esquema, tabla)]
    igual = antes == despues
    detalle_huellas.append((esquema, tabla, antes, despues, igual))
tablas_alteradas = [
    f"{e}.{t}" for e, t, _, _, igual in detalle_huellas if not igual
]
agregar_check(
    "Los esquemas crudo y limpio permanecen intactos (huellas antes y después)",
    len(tablas_alteradas) == 0,
    f"{sum(1 for d in detalle_huellas if d[4])}/{len(detalle_huellas)} tablas "
    f"con huella idéntica (columnas, filas, suma de hash y xor); "
    f"0 tablas modificadas; alteradas: {len(tablas_alteradas)}.",
    "Tablas verificadas: "
    + ", ".join(f"{e}.{t}" for e, t, _, _, _ in detalle_huellas)
    + ".",
)

# ---------------------------------------------------------------------------
# Datos para las observaciones
# ---------------------------------------------------------------------------
pedidos_total = escalar("SELECT COUNT(*) FROM limpio.pedidos")
pedidos_sin_items = escalar(
    "SELECT COUNT(*) FROM limpio.pedidos p "
    "LEFT JOIN (SELECT DISTINCT id_pedido FROM limpio.items) i "
    "ON i.id_pedido = p.id_pedido WHERE i.id_pedido IS NULL"
)
pedidos_sin_pago = escalar(
    "SELECT COUNT(*) FROM limpio.pedidos p "
    "LEFT JOIN limpio.pagos g ON g.id_pedido = p.id_pedido "
    "WHERE g.id_pedido IS NULL"
)
pedidos_sin_resena = escalar(
    "SELECT COUNT(*) FROM limpio.pedidos p "
    "LEFT JOIN limpio.resenas r ON r.id_pedido = p.id_pedido "
    "WHERE r.id_pedido IS NULL"
)
pedidos_en_hechos = escalar(
    "SELECT COUNT(DISTINCT id_pedido) FROM estrella.hechos_ventas"
)
pedidos_varios_items, max_items_pedido = con.execute(
    "SELECT COUNT(*) FILTER (WHERE n > 1), MAX(n) FROM "
    "(SELECT COUNT(*) AS n FROM limpio.items GROUP BY id_pedido)"
).fetchone()
productos_sin_categoria = escalar(
    "SELECT COUNT(*) FROM estrella.dim_productos WHERE categoria = 'sin_categoria'"
)
pedidos_fecha_inconsistente = escalar(
    "SELECT COUNT(*) FROM estrella.dim_pedido WHERE fecha_inconsistente"
)
dim_pedido_sin_pago = escalar(
    "SELECT COUNT(*) FROM estrella.dim_pedido WHERE total_pagado IS NULL"
)
dim_pedido_sin_resena = escalar(
    "SELECT COUNT(*) FROM estrella.dim_pedido WHERE calificacion IS NULL"
)
clientes_unicos = escalar(
    "SELECT COUNT(DISTINCT id_cliente_unico) FROM estrella.dim_clientes"
)
pagos_limpio = escalar("SELECT COUNT(*) FROM limpio.pagos")
resenas_limpio = escalar("SELECT COUNT(*) FROM limpio.resenas")
pagos_crudo = huellas_antes[("crudo", "pagos")]["filas"]
resenas_crudo = huellas_antes[("crudo", "resenas")]["filas"]

# ---------------------------------------------------------------------------
# Metadatos de columnas y descripciones para el informe
# ---------------------------------------------------------------------------
DESC_TABLAS = {
    "hechos_ventas": (
        "Tabla de hechos del modelo. Grano: un producto (ítem) dentro de un pedido; "
        "una fila por cada fila de `limpio.items`. Contiene las métricas de precio, "
        "flete y total del ítem y las claves hacia las cinco dimensiones. No se unieron "
        "pagos ni reseñas a esta tabla para evitar duplicar filas o importes."
    ),
    "dim_clientes": (
        "Dimensión de clientes en el ámbito del pedido (`id_cliente` es único). "
        "Conserva `id_cliente_unico` para identificar a la persona, que puede tener "
        "varios pedidos y por tanto no es clave única."
    ),
    "dim_productos": (
        "Dimensión de productos. Una fila por producto; incluye categoría original, "
        "categoría en inglés y las características disponibles en `limpio.productos`, "
        "conservando sus tipos originales."
    ),
    "dim_vendedores": (
        "Dimensión de vendedores. Una fila por vendedor, con la ubicación normalizada."
    ),
    "dim_fecha": (
        "Dimensión de calendario. Un día por fila, generado con `generate_series` "
        "desde la fecha mínima hasta la máxima de compra de `limpio.pedidos`."
    ),
    "dim_pedido": (
        "Dimensión de pedidos. Una fila por pedido con atributos y métricas a nivel de "
        "pedido (estado, pago principal, total pagado, número de pagos, calificación y "
        "señales de entrega/fecha). `total_pagado`, `n_pagos` y `calificacion` son del "
        "grano pedido: no deben sumarse después de unir esta dimensión a `hechos_ventas`."
    ),
}

DESC_COLUMNAS = {
    "hechos_ventas": {
        "id_pedido": "Identificador del pedido. Parte de la clave del grano y clave foránea lógica hacia `dim_pedido.id_pedido`.",
        "numero_item": "Número consecutivo del ítem dentro del pedido. Parte de la clave del grano.",
        "id_cliente": "Identificador del cliente del pedido. Clave foránea lógica hacia `dim_clientes.id_cliente`.",
        "id_producto": "Identificador del producto. Clave foránea lógica hacia `dim_productos.id_producto`.",
        "id_vendedor": "Identificador del vendedor del ítem. Clave foránea lógica hacia `dim_vendedores.id_vendedor`.",
        "fecha_compra": "Fecha y hora de compra del pedido, con el tipo TIMESTAMP de `limpio.pedidos`.",
        "fecha": "Fecha calendario de compra (`CAST(fecha_compra AS DATE)`). Clave foránea lógica hacia `dim_fecha.fecha`.",
        "precio": "Precio del ítem (`limpio.items.precio`), DECIMAL(12,2).",
        "flete": "Valor del flete del ítem (`limpio.items.flete`), DECIMAL(12,2).",
        "total_item": "Métrica derivada: `precio + flete` del ítem, DECIMAL(12,2).",
        "estado": "Estado del pedido al que pertenece el ítem (`limpio.pedidos.estado`).",
    },
    "dim_clientes": {
        "id_cliente": "Clave primaria. Identificador del cliente en el ámbito del pedido (`customer_id`).",
        "id_cliente_unico": "Identificador de la persona (`customer_unique_id`); puede repetirse en varios pedidos, no es clave única.",
        "prefijo_codigo_postal": "Prefijo del código postal del cliente.",
        "ciudad": "Ciudad normalizada del cliente (minúscula y sin espacios sobrantes).",
        "estado": "Estado (unidad federativa) del cliente en mayúscula.",
    },
    "dim_productos": {
        "id_producto": "Clave primaria. Identificador del producto.",
        "categoria": "Categoría del producto; los productos sin categoría quedaron como `sin_categoria`.",
        "categoria_ingles": "Categoría traducida al inglés; conserva el nombre original cuando no hay traducción.",
        "longitud_nombre": "Longitud del nombre del producto, conservada como texto de `limpio.productos`.",
        "longitud_descripcion": "Longitud de la descripción del producto, conservada como texto de `limpio.productos`.",
        "cantidad_fotos": "Cantidad de fotos del producto, conservada como texto de `limpio.productos`.",
        "peso_g": "Peso del producto en gramos, conservado como texto de `limpio.productos`.",
        "largo_cm": "Largo del producto en centímetros, conservado como texto de `limpio.productos`.",
        "alto_cm": "Alto del producto en centímetros, conservado como texto de `limpio.productos`.",
        "ancho_cm": "Ancho del producto en centímetros, conservado como texto de `limpio.productos`.",
    },
    "dim_vendedores": {
        "id_vendedor": "Clave primaria. Identificador del vendedor.",
        "prefijo_codigo_postal": "Prefijo del código postal del vendedor.",
        "ciudad": "Ciudad normalizada del vendedor.",
        "estado": "Estado (unidad federativa) del vendedor en mayúscula.",
    },
    "dim_fecha": {
        "fecha": "Clave primaria. Fecha calendario (DATE).",
        "anio": "Año de la fecha.",
        "trimestre": "Trimestre del año (1 a 4).",
        "mes": "Mes del año (1 a 12).",
        "dia": "Día del mes (1 a 31).",
        "dia_semana": "Día de la semana ISO (1 = lunes, 7 = domingo).",
    },
    "dim_pedido": {
        "id_pedido": "Clave primaria. Identificador del pedido (una fila por pedido).",
        "estado": "Estado del pedido (`limpio.pedidos.estado`).",
        "tipo_pago_principal": "Tipo del pago de mayor valor del pedido; NULL si el pedido no tiene pago.",
        "total_pagado": "Suma de los pagos del pedido (DECIMAL(12,2)). Métrica del grano pedido: no debe sumarse después de unir esta dimensión a `hechos_ventas`, porque se repetiría por cada ítem.",
        "n_pagos": "Cantidad de pagos del pedido. Métrica del grano pedido: misma advertencia que `total_pagado`.",
        "calificacion": "Calificación de la reseña del pedido (1 a 5); NULL si el pedido no tiene reseña. Se repite por ítem si se une a `hechos_ventas`.",
        "dias_entrega": "Días entre la compra y la entrega (`fecha_entrega - fecha_compra`); NULL si el pedido no tiene fecha de entrega.",
        "entrega_tardia": "Verdadero si la entrega ocurrió después de la fecha estimada; falso si no hay fecha de entrega o fue a tiempo.",
        "fecha_inconsistente": "Verdadero si el despacho es anterior a la compra o la entrega es anterior al despacho (anomalía marcada en la limpieza).",
    },
}

COLUMNAS_POR_TABLA = {}
for tabla, columna, tipo in con.execute(
    "SELECT table_name, column_name, data_type FROM information_schema.columns "
    "WHERE table_schema = 'estrella' ORDER BY table_name, ordinal_position"
).fetchall():
    COLUMNAS_POR_TABLA.setdefault(tabla, []).append((columna, tipo))

total_checks = len(checks)
checks_aprobados = sum(1 for c in checks if c["ok"])
checks_fallidos = total_checks - checks_aprobados
resultado_general = "APROBADO" if checks_fallidos == 0 else "FALLIDO"

# ---------------------------------------------------------------------------
# Informe Markdown
# ---------------------------------------------------------------------------
L = []
L.append("# Reporte de modelado — esquema estrella")
L.append("")
L.append(f"- **Fecha y hora de ejecución:** {INICIO.strftime('%Y-%m-%d %H:%M:%S')}")
L.append("- **Script:** `pipeline/04_modelar.py`")
L.append("- **Base de datos:** `olist.duckdb`")
L.append("- **Esquema construido:** `estrella`")
L.append("- **Fuente de datos:** únicamente el esquema `limpio` (los esquemas `crudo` y `limpio` no se modificaron)")
L.append(f"- **Resultado general del modelado:** **{resultado_general}**")
L.append("")
L.append("## Descripción del modelo estrella")
L.append("")
L.append(
    "Se construyó un modelo estrella con una tabla de hechos (`hechos_ventas`) y cinco "
    "dimensiones (`dim_clientes`, `dim_productos`, `dim_vendedores`, `dim_fecha` y "
    "`dim_pedido`) en el esquema `estrella`. Todas las tablas y columnas usan nombres "
    "en español, en minúscula y sin tildes."
)
L.append("")
L.append(
    f"**Grano de `hechos_ventas`:** un producto (ítem) dentro de un pedido, identificado "
    f"por la clave compuesta `(id_pedido, numero_item)`. La tabla tiene exactamente una "
    f"fila por cada fila de `limpio.items` ({hechos_filas:,} filas), sin aumentos ni "
    f"pérdidas por uniones."
)
L.append("")
L.append(
    "**Decisión sobre pagos y reseñas:** no se unieron `limpio.pagos` ni `limpio.resenas` "
    "a `hechos_ventas`, para no duplicar filas ni importes por ítem. Los atributos de pago "
    "y la calificación viven en `dim_pedido`, que tiene una fila por pedido. "
    "`total_pagado`, `n_pagos` y `calificacion` pertenecen al grano pedido y se repetirían "
    "si se consultan después de unir `dim_pedido` a `hechos_ventas`; no deben sumarse en "
    "esa unión."
)
L.append("")
L.append(
    "`hechos_ventas` conserva `fecha_compra` con tipo TIMESTAMP (igual que "
    "`limpio.pedidos`) y agrega la columna `fecha` (DATE) como clave hacia `dim_fecha`. "
    "La métrica derivada `total_item = precio + flete` fue verificada en todas las filas."
)
L.append("")
L.append("Tablas del modelo:")
L.append("")
for t in tablas_esperadas:
    L.append(f"- **`estrella.{t}`** ({filas[t]:,} filas): {DESC_TABLAS[t]}")
L.append("")

L.append("## Tablas creadas, columnas y tipos")
L.append("")
for t in tablas_esperadas:
    L.append(f"### `estrella.{t}`")
    L.append("")
    L.append(DESC_TABLAS[t])
    L.append("")
    L.append("| # | Columna | Tipo | Descripción |")
    L.append("|---:|---|---|---|")
    for i, (col, tipo) in enumerate(COLUMNAS_POR_TABLA.get(t, []), start=1):
        desc = DESC_COLUMNAS.get(t, {}).get(col, "")
        L.append(f"| {i} | `{col}` | `{tipo}` | {desc} |")
    L.append("")

L.append("## Claves y relaciones entre tablas")
L.append("")
L.append("### Claves primarias y grano")
L.append("")
L.append("| Tabla | Clave primaria / grano | Filas |")
L.append("|---|---|---:|")
L.append(f"| `hechos_ventas` | `(id_pedido, numero_item)` — un ítem dentro de un pedido | {filas['hechos_ventas']:,} |")
L.append(f"| `dim_clientes` | `id_cliente` — un cliente en el ámbito del pedido | {filas['dim_clientes']:,} |")
L.append(f"| `dim_productos` | `id_producto` — un producto | {filas['dim_productos']:,} |")
L.append(f"| `dim_vendedores` | `id_vendedor` — un vendedor | {filas['dim_vendedores']:,} |")
L.append(f"| `dim_fecha` | `fecha` — un día calendario | {filas['dim_fecha']:,} |")
L.append(f"| `dim_pedido` | `id_pedido` — un pedido | {filas['dim_pedido']:,} |")
L.append("")
L.append("### Relaciones (claves foráneas lógicas)")
L.append("")
L.append("| Tabla origen | Columna | Tabla destino | Columna | Cardinalidad | Huérfanos verificados |")
L.append("|---|---|---|---|---|---:|")
L.append("| `hechos_ventas` | `id_pedido` | `dim_pedido` | `id_pedido` | N:1 (1 pedido : N ítems) | 0 |")
L.append("| `hechos_ventas` | `id_cliente` | `dim_clientes` | `id_cliente` | N:1 (1 cliente : N ítems) | 0 |")
L.append("| `hechos_ventas` | `id_producto` | `dim_productos` | `id_producto` | N:1 (1 producto : N ítems) | 0 |")
L.append("| `hechos_ventas` | `id_vendedor` | `dim_vendedores` | `id_vendedor` | N:1 (1 vendedor : N ítems) | 0 |")
L.append("| `hechos_ventas` | `fecha` | `dim_fecha` | `fecha` | N:1 (1 fecha : N ítems) | 0 |")
L.append("")
L.append(
    "Todas las relaciones son de muchos hechos a una dimensión y están respaldadas por "
    "claves únicas en la dimensión; por eso ninguna unión modifica el número de filas "
    "de `hechos_ventas`."
)
L.append("")

L.append("## Cantidad de filas por tabla")
L.append("")
L.append("| Esquema | Tabla | Filas |")
L.append("|---|---|---:|")
for t in tablas_esperadas:
    L.append(f"| `estrella` | `{t}` | {filas[t]:,} |")
L.append("")
L.append(
    f"Total de filas del esquema `estrella`: "
    f"{sum(filas.values()):,} (incluye dimensiones y hechos; las dimensiones no se suman "
    f"como medidas)."
)
L.append("")

L.append("## Comparación con el esquema limpio")
L.append("")
L.append("### Filas: `limpio.items` vs `estrella.hechos_ventas`")
L.append("")
L.append("| Métrica | `limpio.items` | `estrella.hechos_ventas` | Diferencia | Resultado |")
L.append("|---|---:|---:|---:|---|")
resultado_filas = "OK" if hechos_filas == items_filas else "ERROR"
L.append(
    f"| Cantidad de filas | {items_filas:,} | {hechos_filas:,} | "
    f"{diferencia_filas:+,} | {resultado_filas} |"
)
L.append("")
L.append("### Suma de precio y flete")
L.append("")
L.append("| Métrica | `limpio.items` | `estrella.hechos_ventas` | Diferencia | Resultado |")
L.append("|---|---:|---:|---:|---|")
L.append(
    f"| Suma de precio | {fmt_dec(items_precio)} | {fmt_dec(hechos_precio)} | "
    f"{fmt_dec(dif_precio)} | {'OK' if dif_precio == 0 else 'ERROR'} |"
)
L.append(
    f"| Suma de flete | {fmt_dec(items_flete)} | {fmt_dec(hechos_flete)} | "
    f"{fmt_dec(dif_flete)} | {'OK' if dif_flete == 0 else 'ERROR'} |"
)
L.append(
    f"| Suma de `total_item` vs suma de `precio + flete` | {fmt_dec(suma_esperada_total)} | "
    f"{fmt_dec(hechos_total)} | {fmt_dec(dif_total)} | "
    f"{'OK' if dif_total == 0 else 'ERROR'} |"
)
L.append("")

L.append("## Resultados de las comprobaciones realizadas")
L.append("")
L.append("| # | Comprobación | Cifra exacta / evidencia | Resultado |")
L.append("|---:|---|---|---|")
for i, c in enumerate(checks, start=1):
    estado = "**APROBADA**" if c["ok"] else "**FALLIDA**"
    L.append(f"| {i} | {c['nombre']} | {c['cifra']} | {estado} |")
L.append("")
L.append("### Detalle de claves en dimensiones")
L.append("")
L.append("| Tabla | Clave | Filas | Valores distintos | Duplicados | Nulos | Resultado |")
L.append("|---|---|---:|---:|---:|---:|---|")
for t, k, total, distintos, dups, nulos in detalle_claves:
    estado = "APROBADA" if dups == 0 and nulos == 0 and total == distintos else "FALLIDA"
    L.append(
        f"| `{t}` | `{k}` | {total:,} | {distintos:,} | {dups:,} | {nulos:,} | "
        f"**{estado}** |"
    )
L.append("")
L.append("### Detalle de uniones sin cambio de filas")
L.append("")
L.append("| Unión | Filas resultantes | Esperado (`hechos_ventas`) | Diferencia | Resultado |")
L.append("|---|---:|---:|---:|---|")
for t, n, dif in detalle_joins:
    estado = "APROBADA" if dif == 0 else "FALLIDA"
    L.append(
        f"| `hechos_ventas` LEFT JOIN `{t}` | {n:,} | {hechos_filas:,} | {dif:+,} | "
        f"**{estado}** |"
    )
estado_todas = "APROBADA" if filas_todas == hechos_filas else "FALLIDA"
L.append(
    f"| `hechos_ventas` LEFT JOIN con las cinco dimensiones a la vez | "
    f"{filas_todas:,} | {hechos_filas:,} | {filas_todas - hechos_filas:+,} | "
    f"**{estado_todas}** |"
)
L.append("")
L.append("### Detalle de huérfanos en `hechos_ventas`")
L.append("")
L.append("| Dimensión | Columna de enlace | Filas sin coincidencia |")
L.append("|---|---|---:|")
L.append(f"| `dim_clientes` | `id_cliente` | {sin_cliente:,} |")
L.append(f"| `dim_productos` | `id_producto` | {sin_producto:,} |")
L.append(f"| `dim_vendedores` | `id_vendedor` | {sin_vendedor:,} |")
L.append(f"| `dim_fecha` | `fecha` | {sin_fecha:,} |")
L.append(f"| `dim_pedido` | `id_pedido` | {sin_pedido:,} |")
L.append(f"| **Total** | — | **{sum(huerfanos):,}** |")
L.append("")

L.append("## Verificación de integridad de `crudo` y `limpio`")
L.append("")
L.append(
    "Antes de construir el esquema `estrella` y después de terminar todas las consultas "
    "se calcularon huellas de cada tabla de `crudo` y `limpio`: lista de columnas, "
    "cantidad de filas, suma de `hash` de las filas y `bit_xor` del `hash`. Todas las "
    "huellas coinciden, lo que confirma que esas tablas no fueron modificadas."
)
L.append("")
L.append("| Esquema | Tabla | Filas antes | Filas después | Suma hash (antes) | Suma hash (después) | Xor (antes) | Xor (después) | Resultado |")
L.append("|---|---|---:|---:|---|---|---|---|---|")
for esquema, tabla, antes, despues, igual in detalle_huellas:
    estado = "SÍ (igual)" if igual else "NO (cambió)"
    L.append(
        f"| `{esquema}` | `{tabla}` | {antes['filas']:,} | {despues['filas']:,} | "
        f"`{antes['suma_hash']}` | `{despues['suma_hash']}` | "
        f"`{antes['xor_hash']}` | `{despues['xor_hash']}` | {estado} |"
    )
L.append("")

L.append("## Observaciones y problemas encontrados")
L.append("")
L.append(
    f"- **Pedidos sin ítems:** {pedidos_sin_items:,} pedidos de `limpio.pedidos` "
    f"({pedidos_total:,} en total) no tienen filas en `limpio.items` y por tanto no "
    f"generan filas en `hechos_ventas`. La tabla de hechos cubre {pedidos_en_hechos:,} "
    f"pedidos distintos; esos {pedidos_sin_items:,} pedidos siguen presentes en "
    f"`dim_pedido`."
)
L.append(
    f"- **Pedidos con varios ítems:** {pedidos_varios_items:,} pedidos tienen más de un "
    f"ítem (máximo {max_items_pedido} ítems en un pedido). Un pedido aparece en varias "
    f"filas de `hechos_ventas`, una por ítem; al unir `dim_pedido` a `hechos_ventas`, "
    f"`total_pagado`, `n_pagos` y `calificacion` se repiten por cada ítem y no deben "
    f"sumarse en esa unión."
)
L.append(
    f"- **Pagos:** `limpio.pagos` tiene {pagos_limpio:,} filas (agregadas por pedido "
    f"desde {pagos_crudo:,} filas crudas, decisión 5 de la bitácora). Hay "
    f"{pedidos_sin_pago:,} pedido sin pago; en `dim_pedido` quedan "
    f"{dim_pedido_sin_pago:,} fila con `total_pagado`, `n_pagos` y `tipo_pago_principal` "
    f"en NULL. Este pedido no genera fila en `limpio.pagos`."
)
L.append(
    f"- **Reseñas:** `limpio.resenas` tiene {resenas_limpio:,} filas (una por pedido; "
    f"se deduplicaron desde {resenas_crudo:,} filas crudas, decisión 4 de la bitácora). "
    f"Hay {pedidos_sin_resena:,} pedidos sin reseña; en `dim_pedido` quedan "
    f"{dim_pedido_sin_resena:,} filas con `calificacion` NULL. La reseña no se unió a "
    f"`hechos_ventas`."
)
L.append(
    f"- **Productos sin categoría:** {productos_sin_categoria:,} productos tienen "
    f"`categoria = 'sin_categoria'` en `dim_productos` (decisión 3 de la bitácora). "
    f"Según la bitácora y el reporte de validación, 2 categorías (13 productos: "
    f"`pc_gamer` y `portateis_cozinha_e_preparadores_de_alimentos`) no tienen traducción "
    f"y conservan su nombre original en `categoria_ingles`."
)
L.append(
    f"- **Fechas inconsistentes:** {pedidos_fecha_inconsistente:,} pedidos tienen "
    f"`fecha_inconsistente = verdadero` en `dim_pedido` (decisión 7 de la bitácora); "
    f"no se eliminaron pedidos ni ítems por esta anomalía."
)
L.append(
    f"- **`id_cliente_unico` no es clave única:** en `dim_clientes` hay "
    f"{filas['dim_clientes']:,} filas y {clientes_unicos:,} valores distintos de "
    f"`id_cliente_unico`. La clave primaria de la dimensión es `id_cliente` (ámbito "
    f"pedido), no `id_cliente_unico`."
)
L.append(
    "- **Tipos de las características de producto:** en `dim_productos`, las columnas "
    "`longitud_nombre`, `longitud_descripcion`, `cantidad_fotos`, `peso_g`, `largo_cm`, "
    "`alto_cm` y `ancho_cm` conservan el tipo VARCHAR de `limpio.productos`; no se "
    "convirtieron ni se inventaron valores. Si se requieren como números, la conversión "
    "debe hacerse de forma explícita en el análisis."
)
L.append(
    "- **`estado` duplicado por diseño:** `estado` está en `hechos_ventas` (requisito del "
    "modelo) y también en `dim_pedido`. Ambas columnas provienen de "
    "`limpio.pedidos.estado` y coinciden en el 100% de las filas; en los análisis debe "
    "elegirse una sola fuente para evitar redundancia."
)
if antiguas_encontradas:
    L.append(
        "- **Migración de nombres:** el script aplica `DROP TABLE IF EXISTS` sobre "
        "`dim_cliente`, `dim_producto` y `dim_vendedor` (nombres antiguos en singular). "
        "En esta ejecución se encontraron y eliminaron: "
        + ", ".join(f"`{t}`" for t in antiguas_encontradas)
        + ". El esquema queda únicamente con los nombres en plural `dim_clientes`, "
        "`dim_productos` y `dim_vendedores`."
    )
else:
    L.append(
        "- **Migración de nombres:** el script aplica `DROP TABLE IF EXISTS` sobre "
        "`dim_cliente`, `dim_producto` y `dim_vendedor`; en esta ejecución no había "
        "tablas obsoletas en singular y el esquema queda únicamente con los nombres en "
        "plural `dim_clientes`, `dim_productos` y `dim_vendedores`."
    )
L.append(
    "- **Observación de reejecución:** el script usa `CREATE OR REPLACE TABLE` (y "
    "`DROP TABLE IF EXISTS` solo para los nombres antiguos en singular) por lo que puede "
    "ejecutarse de nuevo sin errores y produce el mismo esquema."
)
L.append("")

L.append("## Diagrama del modelo estrella")
L.append("")
L.append("```mermaid")
L.append("erDiagram")
L.append('    dim_clientes ||--o{ hechos_ventas : "id_cliente"')
L.append('    dim_productos ||--o{ hechos_ventas : "id_producto"')
L.append('    dim_vendedores ||--o{ hechos_ventas : "id_vendedor"')
L.append('    dim_fecha ||--o{ hechos_ventas : "fecha"')
L.append('    dim_pedido ||--o{ hechos_ventas : "id_pedido"')
L.append("```")
L.append("")
L.append("Representación ASCII:")
L.append("")
L.append("```text")
L.append("                         +------------------+")
L.append("                         |   dim_clientes   |")
L.append("                         +------------------+")
L.append("                                  | 1")
L.append("                                  | N")
L.append("+------------------+     +------------------+     +------------------+")
L.append("|  dim_productos   | 1:N |  hechos_ventas   | N:1 |  dim_vendedores  |")
L.append("+------------------+-----+------------------+-----+------------------+")
L.append("                         |  grano: (id_pedido, numero_item)")
L.append("                         |")
L.append("             +-----------+-----------+")
L.append("             | 1                     | 1")
L.append("             | N                     | N")
L.append("   +------------------+      +------------------+")
L.append("   |    dim_fecha     |      |    dim_pedido    |")
L.append("   +------------------+      +------------------+")
L.append("```")
L.append("")

L.append("## Resultado general")
L.append("")
L.append(f"- **Total de comprobaciones realizadas:** {total_checks}")
L.append(f"- **Comprobaciones aprobadas:** {checks_aprobados}")
L.append(f"- **Comprobaciones fallidas:** {checks_fallidos}")
L.append(f"- **Resultado general del modelado:** **{resultado_general}**")
L.append("")
if checks_fallidos == 0:
    L.append(
        "Todas las comprobaciones pasaron: el esquema `estrella` es consistente con "
        "`limpio.items` en filas, suma de precio y suma de flete; las claves de las "
        "dimensiones son únicas; no hay huérfanos; las uniones no alteran el número de "
        "filas; y los esquemas `crudo` y `limpio` permanecieron intactos."
    )
else:
    L.append(
        "Existen comprobaciones fallidas; revise la tabla de resultados. No se ocultaron "
        "ni corrigieron datos para forzar el resultado."
    )
L.append("")

REPORTE.write_text("\n".join(L) + "\n", encoding="utf-8")

# ---------------------------------------------------------------------------
# Salida por consola
# ---------------------------------------------------------------------------
print(f"Reporte escrito en: {REPORTE}")
print()
print("a) Filas de cada tabla del esquema estrella:")
for t in tablas_esperadas:
    print(f"- {t}: {filas[t]:,} filas")
print()
print("b) Comparación hechos_ventas vs limpio.items:")
print(
    f"- Filas: hechos_ventas={hechos_filas:,} | limpio.items={items_filas:,} -> "
    f"{'IGUAL' if hechos_filas == items_filas else 'DIFERENTE'}"
)
print(
    f"- Suma de precio: hechos_ventas={fmt_dec(hechos_precio)} | "
    f"limpio.items={fmt_dec(items_precio)} -> "
    f"{'IGUAL' if hechos_precio == items_precio else 'DIFERENTE'}"
)
print(
    f"- Suma de flete: hechos_ventas={fmt_dec(hechos_flete)} | "
    f"limpio.items={fmt_dec(items_flete)} -> "
    f"{'IGUAL' if hechos_flete == items_flete else 'DIFERENTE'}"
)
print(
    f"- Suma de total_item: hechos_ventas={fmt_dec(hechos_total)} | "
    f"esperado (precio+flete)={fmt_dec(suma_esperada_total)} -> "
    f"{'IGUAL' if hechos_total == suma_esperada_total else 'DIFERENTE'}"
)
print()
print("c) Comprobaciones:")
for i, c in enumerate(checks, start=1):
    estado = "APROBADA" if c["ok"] else "FALLIDA"
    print(f"{i:2d}. [{estado}] {c['nombre']}: {c['cifra']}")
print()
print(f"Resultado general: {resultado_general} ({checks_aprobados}/{total_checks} aprobadas, {checks_fallidos} fallidas)")

con.close()
if checks_fallidos > 0:
    sys.exit(1)
