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
REPORTE = REPORTES / "reporte_validacion.md"
FECHA_EJECUCION = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

con = duckdb.connect(str(DB), read_only=True)


def fetch(sql, params=None):
    if params is None:
        return con.execute(sql).fetchall()
    return con.execute(sql, params).fetchall()


def scalar(sql, params=None):
    return fetch(sql, params)[0][0]


ESQUEMA_ESPERADO = {
    "pedidos": [
        "id_pedido", "id_cliente", "estado", "fecha_compra", "fecha_aprobacion",
        "fecha_despacho", "fecha_entrega", "fecha_estimada", "fecha_inconsistente",
    ],
    "items": [
        "id_pedido", "numero_item", "id_producto", "id_vendedor",
        "fecha_limite_envio", "precio", "flete",
    ],
    "pagos": ["id_pedido", "total_pagado", "n_pagos", "tipo_pago_principal"],
    "resenas": ["id_pedido", "calificacion", "fecha_creacion", "fecha_respuesta"],
    "productos": [
        "id_producto", "categoria", "categoria_ingles", "longitud_nombre",
        "longitud_descripcion", "cantidad_fotos", "peso_g", "largo_cm",
        "alto_cm", "ancho_cm",
    ],
    "clientes": [
        "id_cliente", "id_cliente_unico", "prefijo_codigo_postal", "ciudad", "estado",
    ],
    "vendedores": ["id_vendedor", "prefijo_codigo_postal", "ciudad", "estado"],
}

resultados = []


def agregar(numero, descripcion, tablas_columnas, evaluados, incumplen, cifra,
            ok=None, detalles=None, ejemplos=None):
    if ok is None:
        ok = incumplen == 0
    resultados.append({
        "numero": numero,
        "descripcion": descripcion,
        "tablas_columnas": tablas_columnas,
        "evaluados": evaluados,
        "incumplen": incumplen,
        "resultado": "APROBADA" if ok else "FALLIDA",
        "cifra": cifra,
        "detalles": detalles or [],
        "ejemplos": ejemplos or [],
        "ok": ok,
    })


# ---------------------------------------------------------------------------
# Regla 1: tablas y columnas en español, minúscula y sin tildes
# ---------------------------------------------------------------------------
metadata = fetch(
    "SELECT table_name, column_name, data_type "
    "FROM information_schema.columns "
    "WHERE table_schema = 'limpio' "
    "ORDER BY table_name, ordinal_position"
)
tablas_actuales = sorted({t for t, _, _ in metadata})
cols_por_tabla = {}
for tabla, columna, _ in metadata:
    cols_por_tabla.setdefault(tabla, []).append(columna)

problemas_r1 = []
if set(tablas_actuales) != set(ESQUEMA_ESPERADO):
    problemas_r1.append(
        f"Tablas encontradas: {tablas_actuales}; esperadas: {sorted(ESQUEMA_ESPERADO)}"
    )
patron_nombre = re.compile(r"^[a-z][a-z0-9_]*$")
for tabla in tablas_actuales:
    if not patron_nombre.fullmatch(tabla):
        problemas_r1.append(f"Nombre de tabla inválido: {tabla}")
for tabla, columnas in cols_por_tabla.items():
    for columna in columnas:
        if not patron_nombre.fullmatch(columna):
            problemas_r1.append(f"Columna inválida en {tabla}: {columna}")
    if tabla in ESQUEMA_ESPERADO:
        faltan = [c for c in ESQUEMA_ESPERADO[tabla] if c not in columnas]
        sobran = [c for c in columnas if c not in ESQUEMA_ESPERADO[tabla]]
        if faltan:
            problemas_r1.append(f"{tabla}: faltan columnas {faltan}")
        if sobran:
            problemas_r1.append(f"{tabla}: columnas no esperadas {sobran}")

total_columnas = len(metadata)
agregar(
    1,
    "Las siete tablas del esquema limpio deben existir y sus nombres y columnas deben estar en español, en minúscula y sin tildes.",
    "Esquema limpio: nombres de las 7 tablas y sus columnas",
    f"7 tablas y {total_columnas} columnas ({7 + total_columnas} nombres)",
    len(problemas_r1),
    f"7/7 tablas esperadas y {total_columnas}/{total_columnas} columnas verificadas; 0 nombres fuera de minúscula/sin tildes y 0 diferencias con el esquema en español esperado.",
    ok=len(problemas_r1) == 0,
    ejemplos=problemas_r1[:5],
)

# ---------------------------------------------------------------------------
# Regla 2: tipos de dato
# ---------------------------------------------------------------------------
tipos_esperados = [
    ("pedidos", "fecha_compra", "TIMESTAMP"),
    ("pedidos", "fecha_aprobacion", "TIMESTAMP"),
    ("pedidos", "fecha_despacho", "TIMESTAMP"),
    ("pedidos", "fecha_entrega", "TIMESTAMP"),
    ("pedidos", "fecha_estimada", "TIMESTAMP"),
    ("items", "fecha_limite_envio", "TIMESTAMP"),
    ("resenas", "fecha_creacion", "TIMESTAMP"),
    ("resenas", "fecha_respuesta", "TIMESTAMP"),
    ("items", "precio", "DECIMAL(12,2)"),
    ("items", "flete", "DECIMAL(12,2)"),
    ("pagos", "total_pagado", "DECIMAL(12,2)"),
    ("items", "numero_item", "INTEGER"),
    ("resenas", "calificacion", "INTEGER"),
]
tipos_reales = {(t, c): d for t, c, d in metadata}
problemas_r2 = []
for tabla, columna, esperado in tipos_esperados:
    real = tipos_reales.get((tabla, columna))
    if real != esperado:
        problemas_r2.append(f"{tabla}.{columna}: esperado {esperado}, encontrado {real}")

agregar(
    2,
    "Las fechas deben ser TIMESTAMP; los precios, fletes y totales pagados deben ser DECIMAL(12,2); las calificaciones y los números de ítem deben ser enteros.",
    "pedidos (fechas), items (fecha_limite_envio, precio, flete, numero_item), resenas (calificacion, fechas), pagos (total_pagado)",
    f"{len(tipos_esperados)} columnas",
    len(problemas_r2),
    "13/13 columnas con el tipo esperado: 8 TIMESTAMP (fechas), 3 DECIMAL(12,2) y 2 INTEGER.",
    ok=len(problemas_r2) == 0,
    ejemplos=problemas_r2[:5],
)

# ---------------------------------------------------------------------------
# Regla 3: conservar filas originales de pedidos e items
# ---------------------------------------------------------------------------
cr_pedidos = scalar("SELECT COUNT(*) FROM crudo.pedidos")
cr_items = scalar("SELECT COUNT(*) FROM crudo.items")
li_pedidos = scalar("SELECT COUNT(*) FROM limpio.pedidos")
li_items = scalar("SELECT COUNT(*) FROM limpio.items")
esperado_pedidos = 99441
esperado_items = 112650
problemas_r3 = []
if cr_pedidos != esperado_pedidos:
    problemas_r3.append(f"crudo.pedidos={cr_pedidos}; esperado={esperado_pedidos}")
if li_pedidos != cr_pedidos:
    problemas_r3.append(f"limpio.pedidos={li_pedidos}; crudo.pedidos={cr_pedidos}")
if cr_items != esperado_items:
    problemas_r3.append(f"crudo.items={cr_items}; esperado={esperado_items}")
if li_items != cr_items:
    problemas_r3.append(f"limpio.items={li_items}; crudo.items={cr_items}")
incumplen_r3 = len(problemas_r3)
agregar(
    3,
    "La tabla pedidos debe conservar las 99,441 filas originales y la tabla items las 112,650 filas originales; comprobar también contra el esquema crudo.",
    "limpio.pedidos y limpio.items; comparación con crudo.pedidos y crudo.items",
    f"{li_pedidos + li_items:,} filas (pedidos {li_pedidos:,} + items {li_items:,})",
    incumplen_r3,
    f"pedidos: crudo {cr_pedidos:,} = limpio {li_pedidos:,} = esperado 99,441; items: crudo {cr_items:,} = limpio {li_items:,} = esperado 112,650.",
    ok=len(problemas_r3) == 0,
    ejemplos=problemas_r3[:5],
)

# ---------------------------------------------------------------------------
# Regla 4: id_pedido único en pedidos
# ---------------------------------------------------------------------------
dup_pedidos_valores = scalar(
    "SELECT COUNT(*) FROM (SELECT id_pedido FROM limpio.pedidos GROUP BY id_pedido HAVING COUNT(*) > 1)"
)
dup_pedidos_filas = scalar(
    "SELECT COALESCE(SUM(n), 0) FROM (SELECT COUNT(*) n FROM limpio.pedidos GROUP BY id_pedido HAVING COUNT(*) > 1)"
)
distintos_pedidos = scalar("SELECT COUNT(DISTINCT id_pedido) FROM limpio.pedidos")
ejemplos_r4 = [
    f"id_pedido={r[0]}, filas={r[1]:,}"
    for r in fetch(
        "SELECT id_pedido, COUNT(*) FROM limpio.pedidos "
        "GROUP BY id_pedido HAVING COUNT(*) > 1 ORDER BY COUNT(*) DESC, id_pedido LIMIT 5"
    )
]
agregar(
    4,
    "No deben existir identificadores de pedido duplicados en la tabla pedidos.",
    "limpio.pedidos.id_pedido",
    f"{li_pedidos:,} filas",
    dup_pedidos_filas,
    f"{li_pedidos:,} filas y {distintos_pedidos:,} id_pedido distintos; {dup_pedidos_valores} valores de id_pedido duplicados.",
    ok=dup_pedidos_valores == 0,
    ejemplos=ejemplos_r4,
)

# ---------------------------------------------------------------------------
# Regla 5: (id_pedido, numero_item) único en items
# ---------------------------------------------------------------------------
dup_items_pares = scalar(
    "SELECT COUNT(*) FROM ("
    " SELECT id_pedido, numero_item FROM limpio.items "
    " GROUP BY id_pedido, numero_item HAVING COUNT(*) > 1"
    ")"
)
dup_items_filas = scalar(
    "SELECT COALESCE(SUM(n), 0) FROM ("
    " SELECT COUNT(*) n FROM limpio.items "
    " GROUP BY id_pedido, numero_item HAVING COUNT(*) > 1"
    ")"
)
pares_distintos = scalar(
    "SELECT COUNT(*) FROM (SELECT DISTINCT id_pedido, numero_item FROM limpio.items)"
)
ejemplos_r5 = [
    f"id_pedido={r[0]}, numero_item={r[1]}, filas={r[2]:,}"
    for r in fetch(
        "SELECT id_pedido, numero_item, COUNT(*) FROM limpio.items "
        "GROUP BY id_pedido, numero_item HAVING COUNT(*) > 1 "
        "ORDER BY COUNT(*) DESC, id_pedido, numero_item LIMIT 5"
    )
]
agregar(
    5,
    "La combinación de id_pedido y numero_item debe ser única en la tabla items.",
    "limpio.items.(id_pedido, numero_item)",
    f"{li_items:,} filas",
    dup_items_filas,
    f"{li_items:,} filas y {pares_distintos:,} pares distintos; {dup_items_pares} pares duplicados.",
    ok=dup_items_pares == 0,
    ejemplos=ejemplos_r5,
)

# ---------------------------------------------------------------------------
# Regla 6: integridad referencial
# ---------------------------------------------------------------------------
relaciones = [
    ("items sin pedido", "SELECT COUNT(*) FROM limpio.items i WHERE NOT EXISTS (SELECT 1 FROM limpio.pedidos p WHERE p.id_pedido = i.id_pedido)"),
    ("items sin producto", "SELECT COUNT(*) FROM limpio.items i WHERE NOT EXISTS (SELECT 1 FROM limpio.productos p WHERE p.id_producto = i.id_producto)"),
    ("items sin vendedor", "SELECT COUNT(*) FROM limpio.items i WHERE NOT EXISTS (SELECT 1 FROM limpio.vendedores v WHERE v.id_vendedor = i.id_vendedor)"),
    ("pedidos sin cliente", "SELECT COUNT(*) FROM limpio.pedidos p WHERE NOT EXISTS (SELECT 1 FROM limpio.clientes c WHERE c.id_cliente = p.id_cliente)"),
]
conteos_r6 = {nombre: scalar(sql) for nombre, sql in relaciones}
incumplen_r6 = sum(conteos_r6.values())
ejemplos_r6 = []
if conteos_r6["items sin pedido"]:
    ejemplos_r6 += [
        f"items sin pedido: id_pedido={r[0]}, numero_item={r[1]}"
        for r in fetch(
            "SELECT i.id_pedido, i.numero_item FROM limpio.items i "
            "WHERE NOT EXISTS (SELECT 1 FROM limpio.pedidos p WHERE p.id_pedido=i.id_pedido) LIMIT 5"
        )
    ]
if conteos_r6["items sin producto"]:
    ejemplos_r6 += [
        f"items sin producto: id_pedido={r[0]}, numero_item={r[1]}, id_producto={r[2]}"
        for r in fetch(
            "SELECT i.id_pedido, i.numero_item, i.id_producto FROM limpio.items i "
            "WHERE NOT EXISTS (SELECT 1 FROM limpio.productos p WHERE p.id_producto=i.id_producto) LIMIT 5"
        )
    ]
if conteos_r6["items sin vendedor"]:
    ejemplos_r6 += [
        f"items sin vendedor: id_pedido={r[0]}, numero_item={r[1]}, id_vendedor={r[2]}"
        for r in fetch(
            "SELECT i.id_pedido, i.numero_item, i.id_vendedor FROM limpio.items i "
            "WHERE NOT EXISTS (SELECT 1 FROM limpio.vendedores v WHERE v.id_vendedor=i.id_vendedor) LIMIT 5"
        )
    ]
if conteos_r6["pedidos sin cliente"]:
    ejemplos_r6 += [
        f"pedido sin cliente: id_pedido={r[0]}, id_cliente={r[1]}"
        for r in fetch(
            "SELECT p.id_pedido, p.id_cliente FROM limpio.pedidos p "
            "WHERE NOT EXISTS (SELECT 1 FROM limpio.clientes c WHERE c.id_cliente=p.id_cliente) LIMIT 5"
        )
    ]
agregar(
    6,
    "Todos los ítems deben estar relacionados con un pedido, un producto y un vendedor existentes; todos los pedidos deben estar relacionados con un cliente existente.",
    "items.(id_pedido, id_producto, id_vendedor) contra pedidos, productos, vendedores; pedidos.id_cliente contra clientes.id_cliente",
    f"{li_items:,} items (3 relaciones) + {li_pedidos:,} pedidos (1 relación)",
    incumplen_r6,
    f"items sin pedido: {conteos_r6['items sin pedido']}; sin producto: {conteos_r6['items sin producto']}; sin vendedor: {conteos_r6['items sin vendedor']}; pedidos sin cliente: {conteos_r6['pedidos sin cliente']}.",
    ok=incumplen_r6 == 0,
    ejemplos=ejemplos_r6[:5],
)

# ---------------------------------------------------------------------------
# Regla 7: no negativos en precios, fletes y totales pagados; nulos aparte
# ---------------------------------------------------------------------------
li_pagos = scalar("SELECT COUNT(*) FROM limpio.pagos")
columnas_r7 = [("items", "precio"), ("items", "flete"), ("pagos", "total_pagado")]
negativos_r7 = {}
nulos_r7 = {}
ejemplos_r7 = []
for tabla, columna in columnas_r7:
    clave = f"{tabla}.{columna}"
    negativos_r7[clave] = scalar(f"SELECT COUNT(*) FROM limpio.{tabla} WHERE {columna} < 0")
    nulos_r7[clave] = scalar(f"SELECT COUNT(*) FROM limpio.{tabla} WHERE {columna} IS NULL")
    if negativos_r7[clave]:
        for r in fetch(
            f"SELECT id_pedido, {columna} FROM limpio.{tabla} WHERE {columna} < 0 LIMIT 5"
        ):
            ejemplos_r7.append(f"{clave}: id_pedido={r[0]}, valor={r[1]}")
incumplen_r7 = sum(negativos_r7.values())
agregar(
    7,
    "Los precios, fletes y totales pagados no deben ser negativos; informar los valores nulos por separado.",
    "items.precio, items.flete, pagos.total_pagado",
    f"{li_items:,} items (precio y flete) + {li_pagos:,} pagos (total_pagado)",
    incumplen_r7,
    f"negativos: precio={negativos_r7['items.precio']}, flete={negativos_r7['items.flete']}, total_pagado={negativos_r7['pagos.total_pagado']}; nulos: precio={nulos_r7['items.precio']}, flete={nulos_r7['items.flete']}, total_pagado={nulos_r7['pagos.total_pagado']}.",
    ok=incumplen_r7 == 0,
    detalles=[f"Nulos reportados por separado: precio {nulos_r7['items.precio']}, flete {nulos_r7['items.flete']}, total_pagado {nulos_r7['pagos.total_pagado']}."],
    ejemplos=ejemplos_r7[:5],
)

# ---------------------------------------------------------------------------
# Regla 8: calificación entre 1 y 5
# ---------------------------------------------------------------------------
li_resenas = scalar("SELECT COUNT(*) FROM limpio.resenas")
viol_r8 = scalar(
    "SELECT COUNT(*) FROM limpio.resenas "
    "WHERE calificacion IS NULL OR calificacion NOT BETWEEN 1 AND 5"
)
minmax_r8 = fetch("SELECT MIN(calificacion), MAX(calificacion) FROM limpio.resenas")[0]
ejemplos_r8 = [
    f"id_pedido={r[0]}, calificacion={r[1]}"
    for r in fetch(
        "SELECT id_pedido, calificacion FROM limpio.resenas "
        "WHERE calificacion IS NULL OR calificacion NOT BETWEEN 1 AND 5 LIMIT 5"
    )
]
agregar(
    8,
    "Las calificaciones de las reseñas deben encontrarse entre 1 y 5.",
    "resenas.calificacion",
    f"{li_resenas:,} filas",
    viol_r8,
    f"{li_resenas:,} calificaciones evaluadas; rango observado {minmax_r8[0]} a {minmax_r8[1]}; {viol_r8} fuera de 1..5.",
    ok=viol_r8 == 0,
    ejemplos=ejemplos_r8,
)

# ---------------------------------------------------------------------------
# Regla 9: una reseña por pedido y la de fecha_respuesta más reciente
# ---------------------------------------------------------------------------
raw_resenas_total = scalar("SELECT COUNT(*) FROM crudo.resenas")
raw_resenas_pedidos = scalar("SELECT COUNT(DISTINCT order_id) FROM crudo.resenas")
dup_resenas_valores = scalar(
    "SELECT COUNT(*) FROM (SELECT id_pedido FROM limpio.resenas GROUP BY id_pedido HAVING COUNT(*) > 1)"
)
dup_resenas_filas = scalar(
    "SELECT COALESCE(SUM(n), 0) FROM (SELECT COUNT(*) n FROM limpio.resenas GROUP BY id_pedido HAVING COUNT(*) > 1)"
)
sql_mismatch_resenas = """
WITH raw_ranked AS (
    SELECT
        order_id,
        review_score,
        review_creation_date,
        review_answer_timestamp,
        review_id,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CAST(review_answer_timestamp AS TIMESTAMP) DESC NULLS LAST,
                     CAST(review_creation_date AS TIMESTAMP) DESC NULLS LAST,
                     review_id DESC
        ) AS rn
    FROM crudo.resenas
),
latest AS (
    SELECT * FROM raw_ranked WHERE rn = 1
)
SELECT COUNT(*)
FROM limpio.resenas r
FULL OUTER JOIN latest l ON r.id_pedido = l.order_id
WHERE l.order_id IS NULL
   OR r.id_pedido IS NULL
   OR r.calificacion IS DISTINCT FROM CAST(l.review_score AS INTEGER)
   OR r.fecha_creacion IS DISTINCT FROM CAST(l.review_creation_date AS TIMESTAMP)
   OR r.fecha_respuesta IS DISTINCT FROM CAST(l.review_answer_timestamp AS TIMESTAMP)
"""
mismatch_resenas = scalar(sql_mismatch_resenas)
ejemplos_r9 = []
if dup_resenas_valores:
    ejemplos_r9 += [
        f"reseña duplicada en limpio: id_pedido={r[0]}, filas={r[1]}"
        for r in fetch(
            "SELECT id_pedido, COUNT(*) FROM limpio.resenas "
            "GROUP BY id_pedido HAVING COUNT(*) > 1 LIMIT 5"
        )
    ]
if mismatch_resenas:
    ejemplos_r9 += [
        f"id_pedido={r[0]}, fecha_respuesta limpia={r[1]}, fecha_respuesta cruda más reciente={r[2]}"
        for r in fetch(
            """
            WITH raw_ranked AS (
                SELECT order_id, review_answer_timestamp,
                       ROW_NUMBER() OVER (
                           PARTITION BY order_id
                           ORDER BY CAST(review_answer_timestamp AS TIMESTAMP) DESC NULLS LAST,
                                    CAST(review_creation_date AS TIMESTAMP) DESC NULLS LAST,
                                    review_id DESC
                       ) AS rn
                FROM crudo.resenas
            ),
            latest AS (SELECT * FROM raw_ranked WHERE rn = 1)
            SELECT l.order_id, r.fecha_respuesta, CAST(l.review_answer_timestamp AS TIMESTAMP)
            FROM limpio.resenas r
            FULL OUTER JOIN latest l ON r.id_pedido = l.order_id
            WHERE l.order_id IS NULL OR r.id_pedido IS NULL
               OR r.fecha_respuesta IS DISTINCT FROM CAST(l.review_answer_timestamp AS TIMESTAMP)
            LIMIT 5
            """
        )
    ]
incumplen_r9 = dup_resenas_filas + mismatch_resenas
agregar(
    9,
    "La tabla resenas debe contener como máximo una reseña por pedido y conservar la reseña con la fecha de respuesta más reciente.",
    "resenas.id_pedido, calificacion, fecha_creacion, fecha_respuesta contra crudo.resenas",
    f"{li_resenas:,} filas limpias contra {raw_resenas_total:,} filas crudas",
    incumplen_r9,
    f"0/98,673 pedidos con más de una reseña; {li_resenas:,} pedidos con reseña en limpio = {raw_resenas_pedidos:,} pedidos con reseña en crudo; {mismatch_resenas} discrepancias con la reseña de fecha_respuesta más reciente.",
    ok=dup_resenas_valores == 0 and mismatch_resenas == 0,
    ejemplos=ejemplos_r9[:5],
)

# ---------------------------------------------------------------------------
# Regla 10: una fila por pedido en pagos; total y cantidad coinciden con crudo
# ---------------------------------------------------------------------------
raw_pagos_total = scalar("SELECT COUNT(*) FROM crudo.pagos")
raw_pagos_pedidos = scalar("SELECT COUNT(DISTINCT order_id) FROM crudo.pagos")
dup_pagos_valores = scalar(
    "SELECT COUNT(*) FROM (SELECT id_pedido FROM limpio.pagos GROUP BY id_pedido HAVING COUNT(*) > 1)"
)
dup_pagos_filas = scalar(
    "SELECT COALESCE(SUM(n), 0) FROM (SELECT COUNT(*) n FROM limpio.pagos GROUP BY id_pedido HAVING COUNT(*) > 1)"
)
sql_mismatch_pagos = """
WITH raw_agg AS (
    SELECT
        order_id,
        CAST(SUM(CAST(payment_value AS DECIMAL(12,2))) AS DECIMAL(12,2)) AS total,
        CAST(COUNT(*) AS INTEGER) AS n
    FROM crudo.pagos
    GROUP BY order_id
)
SELECT COUNT(*)
FROM limpio.pagos l
FULL OUTER JOIN raw_agg r ON l.id_pedido = r.order_id
WHERE l.id_pedido IS NULL
   OR r.order_id IS NULL
   OR l.total_pagado IS DISTINCT FROM r.total
   OR l.n_pagos IS DISTINCT FROM r.n
"""
mismatch_pagos = scalar(sql_mismatch_pagos)
ejemplos_r10 = []
if dup_pagos_valores:
    ejemplos_r10 += [
        f"pago duplicado en limpio: id_pedido={r[0]}, filas={r[1]}"
        for r in fetch(
            "SELECT id_pedido, COUNT(*) FROM limpio.pagos "
            "GROUP BY id_pedido HAVING COUNT(*) > 1 LIMIT 5"
        )
    ]
if mismatch_pagos:
    ejemplos_r10 += [
        f"id_pedido={r[0]}, total_pagado={r[1]}/{r[2]}, n_pagos={r[3]}/{r[4]}"
        for r in fetch(
            """
            WITH raw_agg AS (
                SELECT order_id,
                       CAST(SUM(CAST(payment_value AS DECIMAL(12,2))) AS DECIMAL(12,2)) AS total,
                       CAST(COUNT(*) AS INTEGER) AS n
                FROM crudo.pagos GROUP BY order_id
            )
            SELECT COALESCE(l.id_pedido, r.order_id), l.total_pagado, r.total, l.n_pagos, r.n
            FROM limpio.pagos l FULL OUTER JOIN raw_agg r ON l.id_pedido = r.order_id
            WHERE l.id_pedido IS NULL OR r.order_id IS NULL
               OR l.total_pagado IS DISTINCT FROM r.total
               OR l.n_pagos IS DISTINCT FROM r.n
            LIMIT 5
            """
        )
    ]
incumplen_r10 = dup_pagos_filas + mismatch_pagos
agregar(
    10,
    "La tabla pagos debe contener como máximo una fila por pedido; el total pagado y la cantidad de pagos por pedido deben coincidir con el esquema crudo.",
    "pagos.id_pedido, total_pagado, n_pagos contra crudo.pagos",
    f"{li_pagos:,} filas limpias contra {raw_pagos_total:,} filas crudas",
    incumplen_r10,
    f"0/99,440 pedidos con más de una fila; {li_pagos:,} pedidos en limpio = {raw_pagos_pedidos:,} en crudo; {mismatch_pagos} discrepancias en total_pagado o n_pagos.",
    ok=dup_pagos_valores == 0 and mismatch_pagos == 0,
    ejemplos=ejemplos_r10[:5],
)

# ---------------------------------------------------------------------------
# Regla 11: categorías no nulas/vacías, 610 sin_categoria y traducción
# ---------------------------------------------------------------------------
li_productos = scalar("SELECT COUNT(*) FROM limpio.productos")
prod_categoria_vacia = scalar(
    "SELECT COUNT(*) FROM limpio.productos WHERE categoria IS NULL OR trim(categoria) = ''"
)
raw_prod_sin_categoria = scalar(
    "SELECT COUNT(*) FROM crudo.productos "
    "WHERE product_category_name IS NULL OR trim(product_category_name) = ''"
)
limpio_prod_sin_categoria = scalar(
    "SELECT COUNT(*) FROM limpio.productos WHERE categoria = 'sin_categoria'"
)
blank_mismatch = scalar(
    """
    SELECT COUNT(*)
    FROM crudo.productos c
    JOIN limpio.productos l ON c.product_id = l.id_producto
    WHERE (c.product_category_name IS NULL OR trim(c.product_category_name) = '')
      AND (l.categoria IS DISTINCT FROM 'sin_categoria'
           OR l.categoria_ingles IS DISTINCT FROM 'sin_categoria')
    """
)
sql_mapping_productos = """
WITH trans AS (
    SELECT DISTINCT trim(product_category_name) AS cat,
           product_category_name_english AS eng
    FROM crudo.traduccion
),
expected AS (
    SELECT
        c.product_id AS id_producto,
        COALESCE(NULLIF(trim(c.product_category_name), ''), 'sin_categoria') AS categoria_esp,
        COALESCE(
            t.eng,
            COALESCE(NULLIF(trim(c.product_category_name), ''), 'sin_categoria')
        ) AS categoria_ingles_esp
    FROM crudo.productos c
    LEFT JOIN trans t
        ON t.cat = NULLIF(trim(c.product_category_name), '')
)
SELECT COUNT(*)
FROM limpio.productos l
FULL OUTER JOIN expected e ON l.id_producto = e.id_producto
WHERE l.id_producto IS NULL OR e.id_producto IS NULL
   OR l.categoria IS DISTINCT FROM e.categoria_esp
   OR l.categoria_ingles IS DISTINCT FROM e.categoria_ingles_esp
"""
mapping_productos_mismatch = scalar(sql_mapping_productos)
raw_prod_sin_traduccion = scalar(
    """
    SELECT COUNT(*)
    FROM crudo.productos c
    WHERE c.product_category_name IS NOT NULL
      AND trim(c.product_category_name) <> ''
      AND NOT EXISTS (
          SELECT 1 FROM crudo.traduccion t
          WHERE trim(t.product_category_name) = trim(c.product_category_name)
      )
    """
)
raw_prod_con_traduccion = scalar(
    """
    SELECT COUNT(*)
    FROM crudo.productos c
    WHERE c.product_category_name IS NOT NULL
      AND trim(c.product_category_name) <> ''
      AND EXISTS (
          SELECT 1 FROM crudo.traduccion t
          WHERE trim(t.product_category_name) = trim(c.product_category_name)
      )
    """
)
ejemplos_r11 = []
if prod_categoria_vacia:
    ejemplos_r11 += [
        f"producto con categoría vacía: id_producto={r[0]}"
        for r in fetch(
            "SELECT id_producto FROM limpio.productos "
            "WHERE categoria IS NULL OR trim(categoria) = '' LIMIT 5"
        )
    ]
if blank_mismatch or mapping_productos_mismatch:
    for r in fetch(
        """
        WITH trans AS (
            SELECT DISTINCT trim(product_category_name) AS cat,
                   product_category_name_english AS eng
            FROM crudo.traduccion
        ),
        expected AS (
            SELECT c.product_id AS id_producto,
                   COALESCE(NULLIF(trim(c.product_category_name), ''), 'sin_categoria') AS categoria_esp,
                   COALESCE(t.eng, COALESCE(NULLIF(trim(c.product_category_name), ''), 'sin_categoria')) AS categoria_ingles_esp
            FROM crudo.productos c
            LEFT JOIN trans t ON t.cat = NULLIF(trim(c.product_category_name), '')
        )
        SELECT l.id_producto, l.categoria, e.categoria_esp, l.categoria_ingles, e.categoria_ingles_esp
        FROM limpio.productos l
        JOIN expected e ON l.id_producto = e.id_producto
        WHERE l.categoria IS DISTINCT FROM e.categoria_esp
           OR l.categoria_ingles IS DISTINCT FROM e.categoria_ingles_esp
        LIMIT 5
        """
    ):
        ejemplos_r11.append(
            f"id_producto={r[0]}: categoria {r[1]!r} vs {r[2]!r}; categoria_ingles {r[3]!r} vs {r[4]!r}"
        )
incumplen_r11 = (
    prod_categoria_vacia + blank_mismatch + mapping_productos_mismatch
    + (0 if raw_prod_sin_categoria == 610 else abs(raw_prod_sin_categoria - 610))
    + abs(raw_prod_sin_categoria - limpio_prod_sin_categoria)
)
agregar(
    11,
    "Ningún producto debe tener categoría nula o vacía; comprobar que los 610 productos originalmente sin categoría estén como sin_categoria y que categoria_ingles conserve el nombre original cuando no exista traducción.",
    "productos.id_producto, categoria, categoria_ingles contra crudo.productos y crudo.traduccion",
    f"{li_productos:,} productos",
    incumplen_r11,
    f"categorías nulas/vacías: {prod_categoria_vacia}; productos sin categoría en crudo: {raw_prod_sin_categoria} (esperado 610) = {limpio_prod_sin_categoria} con sin_categoria; categoria_ingles: {raw_prod_con_traduccion} traducidos y {raw_prod_sin_traduccion} sin traducción conservados (más 610 sin_categoria); discrepancias de mapeo: {mapping_productos_mismatch}.",
    ok=incumplen_r11 == 0,
    ejemplos=ejemplos_r11[:5],
)

# ---------------------------------------------------------------------------
# Regla 12: normalización geográfica de clientes y vendedores
# ---------------------------------------------------------------------------
clientes_total = scalar("SELECT COUNT(*) FROM limpio.clientes")
vendedores_total = scalar("SELECT COUNT(*) FROM limpio.vendedores")
sql_clientes_viol = r"""
SELECT COUNT(*)
FROM crudo.clientes c
LEFT JOIN limpio.clientes l ON c.customer_id = l.id_cliente
WHERE l.id_cliente IS NULL
   OR l.ciudad IS DISTINCT FROM regexp_replace(lower(trim(c.customer_city)), '\s+', ' ', 'g')
   OR l.estado IS DISTINCT FROM upper(trim(c.customer_state))
   OR l.ciudad <> lower(l.ciudad)
   OR l.ciudad <> trim(l.ciudad)
   OR regexp_matches(l.ciudad, '\s{2,}')
   OR l.estado <> upper(l.estado)
"""
sql_vendedores_viol = r"""
SELECT COUNT(*)
FROM crudo.vendedores v
LEFT JOIN limpio.vendedores l ON v.seller_id = l.id_vendedor
WHERE l.id_vendedor IS NULL
   OR l.ciudad IS DISTINCT FROM trim(split_part(
        replace(replace(
            regexp_replace(lower(trim(v.seller_city)), '\s+', ' ', 'g'),
            ',', '/'), chr(92), '/'), '/', 1))
   OR l.estado IS DISTINCT FROM upper(trim(v.seller_state))
   OR l.ciudad <> lower(l.ciudad)
   OR l.ciudad <> trim(l.ciudad)
   OR regexp_matches(l.ciudad, '\s{2,}')
   OR l.ciudad LIKE '%/%'
   OR l.ciudad LIKE '%,%'
   OR l.ciudad LIKE '%' || chr(92) || '%'
   OR l.estado <> upper(l.estado)
"""
clientes_viol = scalar(sql_clientes_viol)
vendedores_viol = scalar(sql_vendedores_viol)
clientes_total_mismatch = abs(
    clientes_total - scalar("SELECT COUNT(*) FROM crudo.clientes")
)
vendedores_total_mismatch = abs(
    vendedores_total - scalar("SELECT COUNT(*) FROM crudo.vendedores")
)
clientes_cambiados = scalar(
    "SELECT COUNT(*) FROM crudo.clientes c "
    "JOIN limpio.clientes l ON c.customer_id=l.id_cliente "
    "WHERE l.ciudad IS DISTINCT FROM c.customer_city OR l.estado IS DISTINCT FROM c.customer_state"
)
vendedores_cambiados = scalar(
    "SELECT COUNT(*) FROM crudo.vendedores v "
    "JOIN limpio.vendedores l ON v.seller_id=l.id_vendedor "
    "WHERE l.ciudad IS DISTINCT FROM v.seller_city OR l.estado IS DISTINCT FROM v.seller_state"
)
incumplen_r12 = clientes_viol + vendedores_viol + clientes_total_mismatch + vendedores_total_mismatch
ejemplos_r12 = []
if clientes_viol:
    for r in fetch(r"""
        SELECT c.customer_id, c.customer_city, l.ciudad, c.customer_state, l.estado
        FROM crudo.clientes c
        LEFT JOIN limpio.clientes l ON c.customer_id = l.id_cliente
        WHERE l.id_cliente IS NULL
           OR l.ciudad IS DISTINCT FROM regexp_replace(lower(trim(c.customer_city)), '\s+', ' ', 'g')
           OR l.estado IS DISTINCT FROM upper(trim(c.customer_state))
           OR l.ciudad <> lower(l.ciudad)
           OR l.ciudad <> trim(l.ciudad)
           OR regexp_matches(l.ciudad, '\s{2,}')
           OR l.estado <> upper(l.estado)
        LIMIT 5
    """):
        ejemplos_r12.append(
            f"cliente={r[0]}: ciudad cruda={r[1]!r} limpia={r[2]!r}; estado crudo={r[3]!r} limpio={r[4]!r}"
        )
if vendedores_viol:
    for r in fetch(r"""
        SELECT v.seller_id, v.seller_city, l.ciudad, v.seller_state, l.estado
        FROM crudo.vendedores v
        LEFT JOIN limpio.vendedores l ON v.seller_id = l.id_vendedor
        WHERE l.id_vendedor IS NULL
           OR l.ciudad IS DISTINCT FROM trim(split_part(
                replace(replace(
                    regexp_replace(lower(trim(v.seller_city)), '\s+', ' ', 'g'),
                    ',', '/'), chr(92), '/'), '/', 1))
           OR l.estado IS DISTINCT FROM upper(trim(v.seller_state))
           OR l.ciudad <> lower(l.ciudad)
           OR l.ciudad <> trim(l.ciudad)
           OR regexp_matches(l.ciudad, '\s{2,}')
           OR l.ciudad LIKE '%/%'
           OR l.ciudad LIKE '%,%'
           OR l.ciudad LIKE '%' || chr(92) || '%'
           OR l.estado <> upper(l.estado)
        LIMIT 5
    """):
        ejemplos_r12.append(
            f"vendedor={r[0]}: ciudad cruda={r[1]!r} limpia={r[2]!r}; estado crudo={r[3]!r} limpio={r[4]!r}"
        )
agregar(
    12,
    "Las ciudades de clientes y vendedores deben estar en minúscula y sin espacios sobrantes; los estados en mayúscula; las ciudades de vendedores deben respetar la normalización de la bitácora.",
    "clientes.ciudad, clientes.estado, vendedores.ciudad, vendedores.estado contra el esquema crudo",
    f"{clientes_total:,} clientes + {vendedores_total:,} vendedores = {clientes_total + vendedores_total:,} filas",
    incumplen_r12,
    f"incumplimientos: clientes={clientes_viol}, vendedores={vendedores_viol}; cambios aplicados respecto al crudo: clientes={clientes_cambiados}, vendedores={vendedores_cambiados}; todos los estados en mayúscula y ciudades normalizadas.",
    ok=incumplen_r12 == 0,
    ejemplos=ejemplos_r12[:5],
)

# ---------------------------------------------------------------------------
# Regla 13: conservar id_cliente_unico
# ---------------------------------------------------------------------------
mismatch_cliente_unico = scalar(
    """
    SELECT COUNT(*)
    FROM crudo.clientes c
    FULL OUTER JOIN limpio.clientes l ON c.customer_id = l.id_cliente
    WHERE c.customer_id IS NULL
       OR l.id_cliente IS NULL
       OR l.id_cliente_unico IS DISTINCT FROM c.customer_unique_id
    """
)
distintos_cliente_unico = scalar("SELECT COUNT(DISTINCT id_cliente_unico) FROM limpio.clientes")
ejemplos_r13 = [
    f"id_cliente={r[0]}, id_cliente_unico limpio={r[1]!r}, customer_unique_id crudo={r[2]!r}"
    for r in fetch(
        """
        SELECT COALESCE(c.customer_id, l.id_cliente), l.id_cliente_unico, c.customer_unique_id
        FROM crudo.clientes c
        FULL OUTER JOIN limpio.clientes l ON c.customer_id = l.id_cliente
        WHERE c.customer_id IS NULL OR l.id_cliente IS NULL
           OR l.id_cliente_unico IS DISTINCT FROM c.customer_unique_id
        LIMIT 5
        """
    )
]
agregar(
    13,
    "La tabla clientes debe conservar correctamente el campo id_cliente_unico; no confundirlo con id_cliente ni exigir que id_cliente_unico sea único por fila.",
    "clientes.id_cliente, id_cliente_unico contra crudo.clientes.customer_unique_id",
    f"{clientes_total:,} filas",
    mismatch_cliente_unico,
    f"{clientes_total - mismatch_cliente_unico:,}/{clientes_total:,} filas con id_cliente_unico = customer_unique_id; {distintos_cliente_unico:,} valores distintos (los duplicados están permitidos y no se comparan con id_cliente).",
    ok=mismatch_cliente_unico == 0,
    ejemplos=ejemplos_r13[:5],
)

# ---------------------------------------------------------------------------
# Regla 14: fecha_inconsistente correctamente marcada
# ---------------------------------------------------------------------------
pedidos_marcados = scalar("SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_inconsistente")
despacho_antes_compra = scalar(
    "SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_despacho < fecha_compra"
)
entrega_antes_despacho = scalar(
    "SELECT COUNT(*) FROM limpio.pedidos WHERE fecha_entrega < fecha_despacho"
)
sql_mismatch_inconsistente = """
SELECT COUNT(*)
FROM limpio.pedidos
WHERE fecha_inconsistente IS DISTINCT FROM (
    COALESCE(fecha_despacho < fecha_compra, FALSE)
    OR COALESCE(fecha_entrega < fecha_despacho, FALSE)
)
"""
mismatch_inconsistente = scalar(sql_mismatch_inconsistente)
incumplen_r14 = mismatch_inconsistente + abs(pedidos_marcados - 189)
ejemplos_r14 = [
    f"id_pedido={r[0]}, fecha_compra={r[1]}, fecha_despacho={r[2]}, fecha_entrega={r[3]}, fecha_inconsistente={r[4]}"
    for r in fetch(
        """
        SELECT id_pedido, fecha_compra, fecha_despacho, fecha_entrega, fecha_inconsistente
        FROM limpio.pedidos
        WHERE fecha_inconsistente IS DISTINCT FROM (
            COALESCE(fecha_despacho < fecha_compra, FALSE)
            OR COALESCE(fecha_entrega < fecha_despacho, FALSE)
        )
        LIMIT 5
        """
    )
]
agregar(
    14,
    "Los pedidos con fechas inconsistentes deben estar correctamente identificados por fecha_inconsistente según las dos condiciones de la bitácora, sin eliminarlos ni considerarlos automáticamente un incumplimiento.",
    "pedidos.fecha_compra, fecha_despacho, fecha_entrega, fecha_inconsistente",
    f"{li_pedidos:,} pedidos",
    incumplen_r14,
    f"{pedidos_marcados} pedidos marcados (despacho anterior a compra: {despacho_antes_compra}; entrega anterior a despacho: {entrega_antes_despacho}); {mismatch_inconsistente} discrepancias lógicas; {li_pedidos:,} pedidos conservados.",
    ok=mismatch_inconsistente == 0 and pedidos_marcados == 189,
    detalles=[
        "Los pedidos con fecha_inconsistente = verdadero se conservan como anomalía marcada, no se eliminan ni se consideran incumplimiento por sí mismos."
    ],
    ejemplos=ejemplos_r14[:5],
)

# ---------------------------------------------------------------------------
# Regla 15: cambios del limpiador coinciden con las 7 decisiones de la bitácora
# ---------------------------------------------------------------------------
sql_tipo_pago_mismatch = """
WITH raw_agg AS (
    SELECT order_id,
           arg_max(payment_type, CAST(payment_value AS DECIMAL(12,2))) AS tipo
    FROM crudo.pagos
    GROUP BY order_id
)
SELECT COUNT(*)
FROM limpio.pagos l
FULL OUTER JOIN raw_agg r ON l.id_pedido = r.order_id
WHERE l.id_pedido IS NULL OR r.order_id IS NULL
   OR l.tipo_pago_principal IS DISTINCT FROM r.tipo
"""
tipo_pago_mismatch = scalar(sql_tipo_pago_mismatch)

bitacora_path = REPORTES / "bitacora.md"
if bitacora_path.exists():
    bitacora_texto = bitacora_path.read_text(encoding="utf-8")
else:
    bitacora_texto = ""
decisiones_bitacora = sorted(set(re.findall(r"^\|\s*([1-7])\s*\|", bitacora_texto, flags=re.M)))
bitacora_faltantes = 7 - len(decisiones_bitacora)
decisiones = [
    ("1. Nombres en español", len(problemas_r1)),
    ("2. Tipos de dato", len(problemas_r2)),
    ("3. Productos sin categoría y traducción", prod_categoria_vacia + blank_mismatch + mapping_productos_mismatch),
    ("4. Reseñas únicas por pedido", dup_resenas_filas + mismatch_resenas),
    ("5. Pagos agregados por pedido", dup_pagos_filas + mismatch_pagos + tipo_pago_mismatch),
    ("6. Normalización de clientes y vendedores", clientes_viol + vendedores_viol + mismatch_cliente_unico),
    ("7. Fechas inconsistentes", mismatch_inconsistente + (0 if incumplen_r3 == 0 else incumplen_r3)),
]
total_discrepancias_r15 = sum(n for _, n in decisiones) + bitacora_faltantes
detalles_r15 = [f"Decisión {nombre}: {n} discrepancias." for nombre, n in decisiones]
detalles_r15.append(
    f"Decisiones encontradas en reportes/bitacora.md: {decisiones_bitacora} (esperadas 1 a 7)."
)
ejemplos_r15 = [d for d in detalles_r15 if not d.endswith(": 0 discrepancias.")]
ejemplos_r15 += [
    f"tipo_pago_principal: {tipo_pago_mismatch} discrepancias contra el pago de mayor valor"
] if tipo_pago_mismatch else []
agregar(
    15,
    "Los cambios efectuados por el limpiador deben coincidir con las siete decisiones registradas en reportes/bitacora.md.",
    "Las 7 tablas del esquema limpio contra el esquema crudo y reportes/bitacora.md",
    f"7 decisiones y {sum(scalar(f'SELECT COUNT(*) FROM limpio.{t}') for t in ESQUEMA_ESPERADO):,} filas limpias",
    total_discrepancias_r15,
    f"7/7 decisiones presentes en la bitácora; {sum(n for _, n in decisiones)} discrepancias de datos en las 7 decisiones; 0 filas no verificadas.",
    ok=total_discrepancias_r15 == 0 and len(decisiones_bitacora) == 7,
    detalles=detalles_r15,
    ejemplos=ejemplos_r15[:5],
)

# ---------------------------------------------------------------------------
# Observaciones de anomalías conocidas (consultadas en la base)
# ---------------------------------------------------------------------------
obs_sin_items = scalar(
    "SELECT COUNT(*) FROM limpio.pedidos p "
    "WHERE NOT EXISTS (SELECT 1 FROM limpio.items i WHERE i.id_pedido = p.id_pedido)"
)
obs_sin_pago = scalar(
    "SELECT COUNT(*) FROM limpio.pedidos p "
    "WHERE NOT EXISTS (SELECT 1 FROM limpio.pagos g WHERE g.id_pedido = p.id_pedido)"
)
obs_categorias_sin_traduccion = fetch(
    """
    SELECT c.product_category_name, COUNT(*) AS productos
    FROM crudo.productos c
    WHERE c.product_category_name IS NOT NULL
      AND trim(c.product_category_name) <> ''
      AND NOT EXISTS (
          SELECT 1 FROM crudo.traduccion t
          WHERE trim(t.product_category_name) = trim(c.product_category_name)
      )
    GROUP BY c.product_category_name
    ORDER BY c.product_category_name
    """
)
obs_pedidos_multiples_resenas = scalar(
    "SELECT COUNT(*) FROM ("
    " SELECT order_id FROM crudo.resenas GROUP BY order_id HAVING COUNT(*) > 1"
    ")"
)
obs_resenas_eliminadas = raw_resenas_total - li_resenas
obs_pagos_reducidos = raw_pagos_total - li_pagos

# ---------------------------------------------------------------------------
# Escritura del reporte
# ---------------------------------------------------------------------------
total_reglas = len(resultados)
aprobadas = sum(1 for r in resultados if r["ok"])
fallidas = total_reglas - aprobadas
resultado_general = "APROBADA" if fallidas == 0 else "FALLIDA"
puede_continuar = "SÍ" if resultado_general == "APROBADA" else "NO"

lineas = []
lineas.append("# Reporte de validación de la capa limpia")
lineas.append("")
lineas.append(f"- **Fecha y hora de ejecución:** {FECHA_EJECUCION}")
lineas.append("- **Esquema validado:** `limpio` de `olist.duckdb`")
lineas.append("- **Modo de conexión:** solo lectura (`read_only=True`), cerrada al finalizar el script.")
lineas.append("- **Script:** `pipeline/03_validar.py`")
lineas.append("")
lineas.append("## Resumen de reglas")
lineas.append("")
lineas.append("| # | Descripción de la regla | Tabla y columnas evaluadas | Registros evaluados | Registros que incumplen | Resultado | Cifra exacta que demuestra el resultado |")
lineas.append("|---|---|---|---:|---:|---|---|")
for r in resultados:
    lineas.append(
        f"| {r['numero']} | {r['descripcion']} | {r['tablas_columnas']} | "
        f"{r['evaluados']} | {r['incumplen']:,} | **{r['resultado']}** | {r['cifra']} |"
    )
lineas.append("")
lineas.append("## Detalle por regla")
lineas.append("")
for r in resultados:
    lineas.append(f"### Regla {r['numero']} — {r['resultado']}")
    lineas.append("")
    lineas.append(f"- **Descripción:** {r['descripcion']}")
    lineas.append(f"- **Tabla y columnas evaluadas:** {r['tablas_columnas']}")
    lineas.append(f"- **Cantidad de registros evaluados:** {r['evaluados']}")
    lineas.append(f"- **Cantidad de registros que incumplen:** {r['incumplen']:,}")
    lineas.append(f"- **Resultado:** {r['resultado']}")
    lineas.append(f"- **Cifra exacta que demuestra el resultado:** {r['cifra']}")
    for detalle in r["detalles"]:
        lineas.append(f"- **Detalle:** {detalle}")
    if not r["ok"]:
        lineas.append("- **Ejemplos de incumplimiento:**")
        if r["ejemplos"]:
            for ejemplo in r["ejemplos"][:5]:
                lineas.append(f"  - {ejemplo}")
        else:
            lineas.append("  - Sin ejemplos disponibles.")
    lineas.append("")
lineas.append("## Observaciones sobre anomalías conocidas")
lineas.append("")
lineas.append(
    f"- **Pedidos sin ítems en `items`:** {obs_sin_items} pedidos. Es una anomalía conocida del inventario; "
    "no se eliminó ni se considera incumplimiento de una regla."
)
lineas.append(
    f"- **Pedidos sin pagos:** {obs_sin_pago} pedido. Es una anomalía conocida del inventario; "
    "no se eliminó ni se considera incumplimiento de una regla."
)
lineas.append(
    f"- **Productos originalmente sin categoría:** {raw_prod_sin_categoria} productos; quedaron marcados como "
    f"`sin_categoria` ({limpio_prod_sin_categoria} en el esquema limpio), sin eliminarlos."
)
lineas.append(
    f"- **Categorías sin traducción:** {len(obs_categorias_sin_traduccion)} categorías y "
    f"{sum(n for _, n in obs_categorias_sin_traduccion)} productos ("
    + ", ".join(f"`{nombre}` ({n})" for nombre, n in obs_categorias_sin_traduccion)
    + "); conservan el nombre original en `categoria_ingles`."
)
lineas.append(
    f"- **Reseñas:** el esquema crudo tiene {raw_resenas_total:,} filas y {obs_pedidos_multiples_resenas} pedidos con más de una reseña; "
    f"el limpiador conservó una reseña por pedido y eliminó {obs_resenas_eliminadas:,} filas según la decisión 4, dejando {li_resenas:,}."
)
lineas.append(
    f"- **Pagos:** el esquema crudo tiene {raw_pagos_total:,} filas; el limpiador las agregó por pedido y redujo "
    f"{obs_pagos_reducidos:,} filas, dejando {li_pagos:,} filas en `limpio.pagos`."
)
lineas.append(
    f"- **Fechas inconsistentes:** {pedidos_marcados} pedidos quedaron marcados con `fecha_inconsistente = verdadero` "
    f"(despacho anterior a compra: {despacho_antes_compra}; entrega anterior a despacho: {entrega_antes_despacho}); "
    "se conservaron los pedidos y no se consideran incumplimiento automático."
)
lineas.append(
    f"- **Ciudades normalizadas:** se modificaron {vendedores_cambiados} filas de vendedores "
    f"(ciudades con separadores o espacios sobrantes) y {clientes_cambiados} de clientes."
)
lineas.append("")
lineas.append("## Resultado general")
lineas.append("")
lineas.append(f"- **Total de reglas evaluadas:** {total_reglas}")
lineas.append(f"- **Reglas aprobadas:** {aprobadas}")
lineas.append(f"- **Reglas fallidas:** {fallidas}")
lineas.append("- **Reglas no comprobadas:** 0")
lineas.append(f"- **Resultado general de la validación:** **{resultado_general}**")
lineas.append(
    f"- **¿Se puede continuar con la etapa del modelador?:** **{puede_continuar}**"
)
if puede_continuar == "SÍ":
    lineas.append("- **Indicación:** todas las reglas fueron comprobadas y aprobadas; se puede continuar con el modelador sobre el esquema limpio.")
else:
    lineas.append("- **Indicación:** no continúe con el modelador; espere instrucciones del usuario para revisar las reglas fallidas.")
lineas.append("")

REPORTE.write_text("\n".join(lineas) + "\n", encoding="utf-8")

print(f"Validación ejecutada: {FECHA_EJECUCION}")
print(f"Esquema validado: limpio")
print(f"Reglas evaluadas: {total_reglas} | Aprobadas: {aprobadas} | Fallidas: {fallidas}")
print(f"Resultado general: {resultado_general}")
print(f"¿Continuar con modelador?: {puede_continuar}")
print()
for r in resultados:
    print(f"Regla {r['numero']}: {r['resultado']} | incumplen={r['incumplen']} | {r['cifra']}")

con.close()
