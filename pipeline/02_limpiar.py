from pathlib import Path
import sys

import duckdb

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "olist.duckdb"
REPORTES = RAIZ / "reportes"
REPORTES.mkdir(exist_ok=True)

con = duckdb.connect(str(DB))

# Se recrea solo el esquema limpio; el esquema crudo es la única fuente.
con.execute("DROP SCHEMA IF EXISTS limpio CASCADE")
con.execute("CREATE SCHEMA limpio")

# 1 y 2. pedidos: nombres en español, fechas TIMESTAMP y bandera de inconsistencia (decisión 7)
con.execute(
    """
    CREATE OR REPLACE TABLE limpio.pedidos AS
    WITH base AS (
        SELECT
            order_id AS id_pedido,
            customer_id AS id_cliente,
            order_status AS estado,
            CAST(order_purchase_timestamp AS TIMESTAMP) AS fecha_compra,
            CAST(order_approved_at AS TIMESTAMP) AS fecha_aprobacion,
            CAST(order_delivered_carrier_date AS TIMESTAMP) AS fecha_despacho,
            CAST(order_delivered_customer_date AS TIMESTAMP) AS fecha_entrega,
            CAST(order_estimated_delivery_date AS TIMESTAMP) AS fecha_estimada
        FROM crudo.pedidos
    )
    SELECT
        *,
        (
            COALESCE(fecha_despacho < fecha_compra, FALSE)
            OR COALESCE(fecha_entrega < fecha_despacho, FALSE)
        ) AS fecha_inconsistente
    FROM base
    """
)

# 1 y 2. items: nombres en español, fecha TIMESTAMP, precio/flete DECIMAL y número de ítem entero
con.execute(
    """
    CREATE OR REPLACE TABLE limpio.items AS
    SELECT
        order_id AS id_pedido,
        CAST(order_item_id AS INTEGER) AS numero_item,
        product_id AS id_producto,
        seller_id AS id_vendedor,
        CAST(shipping_limit_date AS TIMESTAMP) AS fecha_limite_envio,
        CAST(price AS DECIMAL(12,2)) AS precio,
        CAST(freight_value AS DECIMAL(12,2)) AS flete
    FROM crudo.items
    """
)

# 1, 2 y 5. pagos: una fila por pedido, total pagado, cantidad y tipo principal
con.execute(
    """
    CREATE OR REPLACE TABLE limpio.pagos AS
    WITH base AS (
        SELECT
            order_id AS id_pedido,
            payment_type,
            CAST(payment_value AS DECIMAL(12,2)) AS valor,
            payment_sequential
        FROM crudo.pagos
    )
    SELECT
        id_pedido,
        CAST(SUM(valor) AS DECIMAL(12,2)) AS total_pagado,
        CAST(COUNT(*) AS INTEGER) AS n_pagos,
        arg_max(payment_type, valor) AS tipo_pago_principal
    FROM base
    GROUP BY id_pedido
    """
)

# 2 y 4. resenas: una fila por pedido, conservando la de respuesta más reciente
con.execute(
    """
    CREATE OR REPLACE TABLE limpio.resenas AS
    WITH base AS (
        SELECT
            order_id AS id_pedido,
            CAST(review_score AS INTEGER) AS calificacion,
            CAST(review_creation_date AS TIMESTAMP) AS fecha_creacion,
            CAST(review_answer_timestamp AS TIMESTAMP) AS fecha_respuesta,
            review_id
        FROM crudo.resenas
    ),
    ranked AS (
        SELECT
            id_pedido,
            calificacion,
            fecha_creacion,
            fecha_respuesta,
            ROW_NUMBER() OVER (
                PARTITION BY id_pedido
                ORDER BY fecha_respuesta DESC NULLS LAST,
                         fecha_creacion DESC NULLS LAST,
                         review_id DESC
            ) AS rn
        FROM base
    )
    SELECT id_pedido, calificacion, fecha_creacion, fecha_respuesta
    FROM ranked
    WHERE rn = 1
    """
)

# 1, 2 y 3. productos: categoría sin_categoria, traducción al inglés y nombres en español
con.execute(
    """
    CREATE OR REPLACE TABLE limpio.productos AS
    WITH base AS (
        SELECT
            product_id AS id_producto,
            NULLIF(trim(product_category_name), '') AS categoria_original,
            product_name_lenght,
            product_description_lenght,
            product_photos_qty,
            product_weight_g,
            product_length_cm,
            product_height_cm,
            product_width_cm
        FROM crudo.productos
    )
    SELECT
        b.id_producto,
        COALESCE(b.categoria_original, 'sin_categoria') AS categoria,
        COALESCE(
            t.product_category_name_english,
            COALESCE(b.categoria_original, 'sin_categoria')
        ) AS categoria_ingles,
        b.product_name_lenght AS longitud_nombre,
        b.product_description_lenght AS longitud_descripcion,
        b.product_photos_qty AS cantidad_fotos,
        b.product_weight_g AS peso_g,
        b.product_length_cm AS largo_cm,
        b.product_height_cm AS alto_cm,
        b.product_width_cm AS ancho_cm
    FROM base b
    LEFT JOIN crudo.traduccion t
        ON trim(t.product_category_name) = b.categoria_original
    """
)

# 1 y 6. clientes: ciudad minúscula y sin espacios sobrantes, estado en mayúscula
con.execute(
    r"""
    CREATE OR REPLACE TABLE limpio.clientes AS
    SELECT
        customer_id AS id_cliente,
        customer_unique_id AS id_cliente_unico,
        customer_zip_code_prefix AS prefijo_codigo_postal,
        regexp_replace(lower(trim(customer_city)), '\s+', ' ', 'g') AS ciudad,
        upper(trim(customer_state)) AS estado
    FROM crudo.clientes
    """
)

# 1 y 6. vendedores: ciudad normalizada y cortada antes de barra, coma o barra invertida
con.execute(
    r"""
    CREATE OR REPLACE TABLE limpio.vendedores AS
    WITH base AS (
        SELECT
            seller_id AS id_vendedor,
            seller_zip_code_prefix AS prefijo_codigo_postal,
            regexp_replace(lower(trim(seller_city)), '\s+', ' ', 'g') AS ciudad_norm,
            upper(trim(seller_state)) AS estado
        FROM crudo.vendedores
    )
    SELECT
        id_vendedor,
        prefijo_codigo_postal,
        trim(split_part(
            replace(replace(ciudad_norm, ',', '/'), chr(92), '/'),
            '/',
            1
        )) AS ciudad,
        estado
    FROM base
    """
)


def escalar(sql):
    return con.execute(sql).fetchone()[0]


tablas_limpias = ["pedidos", "items", "pagos", "resenas", "productos", "clientes", "vendedores"]
filas_crudas = {t: escalar(f"SELECT COUNT(*) FROM crudo.{t}") for t in tablas_limpias}
filas_limpias = {t: escalar(f"SELECT COUNT(*) FROM limpio.{t}") for t in tablas_limpias}

total_filas_limpias = sum(filas_limpias.values())
filas_resenas_eliminadas = filas_crudas["resenas"] - filas_limpias["resenas"]
filas_pagos_reducidas = filas_crudas["pagos"] - filas_limpias["pagos"]
filas_con_tipos = (
    filas_crudas["pedidos"] + filas_crudas["items"] + filas_crudas["pagos"] + filas_crudas["resenas"]
)

productos_sin_categoria = escalar(
    "SELECT COUNT(*) FROM crudo.productos "
    "WHERE product_category_name IS NULL OR trim(product_category_name) = ''"
)
productos_traducidos, productos_sin_traduccion_conservados = con.execute(
    "SELECT "
    "  COUNT(*) FILTER (WHERE c.product_category_name IS NOT NULL "
    "    AND trim(c.product_category_name) <> '' "
    "    AND t.product_category_name IS NOT NULL), "
    "  COUNT(*) FILTER (WHERE c.product_category_name IS NOT NULL "
    "    AND trim(c.product_category_name) <> '' "
    "    AND t.product_category_name IS NULL) "
    "FROM crudo.productos c "
    "LEFT JOIN ("
    "  SELECT DISTINCT trim(product_category_name) AS product_category_name "
    "  FROM crudo.traduccion"
    ") t ON t.product_category_name = trim(c.product_category_name)"
).fetchone()
productos_original = productos_sin_traduccion_conservados + productos_sin_categoria

clientes_ciudad_cambios = escalar(
    "SELECT COUNT(*) FROM crudo.clientes c "
    "JOIN limpio.clientes l ON c.customer_id = l.id_cliente "
    "WHERE l.ciudad IS DISTINCT FROM c.customer_city"
)
clientes_estado_cambios = escalar(
    "SELECT COUNT(*) FROM crudo.clientes c "
    "JOIN limpio.clientes l ON c.customer_id = l.id_cliente "
    "WHERE l.estado IS DISTINCT FROM c.customer_state"
)
vendedores_ciudad_cambios = escalar(
    "SELECT COUNT(*) FROM crudo.vendedores v "
    "JOIN limpio.vendedores l ON v.seller_id = l.id_vendedor "
    "WHERE l.ciudad IS DISTINCT FROM v.seller_city"
)
vendedores_estado_cambios = escalar(
    "SELECT COUNT(*) FROM crudo.vendedores v "
    "JOIN limpio.vendedores l ON v.seller_id = l.id_vendedor "
    "WHERE l.estado IS DISTINCT FROM v.seller_state"
)

inconsistentes = con.execute(
    "SELECT "
    "  COUNT(*) FILTER (WHERE fecha_despacho < fecha_compra), "
    "  COUNT(*) FILTER (WHERE fecha_entrega < fecha_despacho), "
    "  COUNT(*) FILTER (WHERE fecha_inconsistente) "
    "FROM limpio.pedidos"
).fetchone()
despacho_antes_compra, entrega_antes_despacho, total_inconsistentes = inconsistentes

lineas = []
lineas.append("# Bitácora de limpieza")
lineas.append("")
lineas.append("Generado por `pipeline/02_limpiar.py` leyendo únicamente el esquema `crudo`.")
lineas.append("Se aplicaron exactamente las 7 decisiones indicadas. No se eliminaron filas de `pedidos` ni de `items`.")
lineas.append("")
lineas.append("## Decisiones aplicadas")
lineas.append("")
lineas.append("| # | Decisión | Tabla | Columna(s) | Qué se hizo | Por qué | Filas afectadas |")
lineas.append("|---|---|---|---|---|---|---:|")
lineas.append(
    f"| 1 | Nombres en español | 7 tablas del esquema limpio | `id_pedido`, `id_cliente`, `id_producto`, `id_vendedor`, `precio`, `flete`, `estado`, etc. | "
    f"Se renombraron las columnas al español, en minúscula y sin tildes. | Cumplir la convención de nombres del proyecto y facilitar el análisis. | "
    f"{total_filas_limpias:,} (todas las filas de las 7 tablas limpias) |"
)
lineas.append(
    f"| 2 | Tipos de dato | `pedidos`, `items`, `pagos`, `resenas` | fechas, `precio`, `flete`, `total_pagado`, `calificacion`, `numero_item` | "
    f"Las fechas pasaron a TIMESTAMP; precio, flete y valor del pago a DECIMAL(12,2); calificación y número de ítem a entero. | "
    f"Dejar las columnas listas para cálculos y comparaciones en el tablero. | "
    f"{filas_con_tipos:,} filas de origen (pedidos {filas_crudas['pedidos']:,}; items {filas_crudas['items']:,}; pagos {filas_crudas['pagos']:,}; resenas {filas_crudas['resenas']:,}) |"
)
lineas.append(
    f"| 3 | Productos sin categoría y traducción | `productos` | `categoria`, `categoria_ingles` | "
    f"Los productos sin categoría quedaron con `sin_categoria`; se agregó `categoria_ingles` desde `traduccion`, conservando el nombre original cuando no hay traducción. | "
    f"Evitar categorías vacías y disponer del nombre en inglés. | "
    f"{productos_sin_categoria:,} filas con categoría reemplazada; `categoria_ingles` en {filas_limpias['productos']:,} filas ({productos_traducidos:,} traducidas y {productos_original:,} conservan el original: {productos_sin_categoria:,} `sin_categoria` y {productos_sin_traduccion_conservados:,} sin traducción) |"
)
lineas.append(
    f"| 4 | Reseñas únicas por pedido | `resenas` | `id_pedido`, `calificacion`, `fecha_creacion`, `fecha_respuesta` | "
    f"Se dejó una sola fila por pedido conservando la reseña con `fecha_respuesta` más reciente. | "
    f"Eliminar duplicados por pedido antes de unir reseñas a hechos. | "
    f"{filas_resenas_eliminadas:,} filas eliminadas ({filas_crudas['resenas']:,} pasan a {filas_limpias['resenas']:,}) |"
)
lineas.append(
    f"| 5 | Pagos agregados por pedido | `pagos` | `id_pedido`, `total_pagado`, `n_pagos`, `tipo_pago_principal` | "
    f"Se agrupó por pedido: suma de pagos, cantidad de pagos y tipo del pago de mayor valor. | "
    f"Permitir unir pagos con pedidos sin multiplicar filas. | "
    f"{filas_crudas['pagos']:,} filas agregadas en {filas_limpias['pagos']:,} ({filas_pagos_reducidas:,} filas menos) |"
)
lineas.append(
    f"| 6 | Normalización de clientes y vendedores | `clientes`, `vendedores` | `ciudad`, `estado`, `id_cliente_unico` | "
    f"Ciudad en minúscula y sin espacios sobrantes; estado en mayúscula. En vendedores se conservó solo el texto anterior a barra, coma o barra invertida. En clientes se conservó `customer_unique_id` como `id_cliente_unico`. | "
    f"Unificar la geografía y evitar valores sucios en dimensiones. | "
    f"clientes: {clientes_ciudad_cambios:,} ciudades y {clientes_estado_cambios:,} estados cambiados, `id_cliente_unico` en {filas_limpias['clientes']:,} filas; vendedores: {vendedores_ciudad_cambios:,} ciudades y {vendedores_estado_cambios:,} estados cambiados |"
)
lineas.append(
    f"| 7 | Marcar fechas inconsistentes | `pedidos` | `fecha_inconsistente` | "
    f"Se marcó verdadero si `fecha_despacho` es anterior a `fecha_compra` o `fecha_entrega` es anterior a `fecha_despacho`; los pedidos no se borraron. | "
    f"Conservar los pedidos anómalos para revisión sin perder información. | "
    f"{total_inconsistentes:,} pedidos marcados (despacho anterior a compra: {despacho_antes_compra:,}; entrega anterior a despacho: {entrega_antes_despacho:,}) |"
)
lineas.append("")
lineas.append("## Filas resultantes del esquema limpio")
lineas.append("")
lineas.append("| Tabla | Filas |")
lineas.append("|---|---:|")
for tabla in tablas_limpias:
    lineas.append(f"| `{tabla}` | {filas_limpias[tabla]:,} |")
lineas.append("")

(REPORTES / "bitacora.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")

print("Tablas del esquema limpio:")
for tabla in tablas_limpias:
    print(f"- {tabla}: {filas_limpias[tabla]:,} filas")
print()
print("Resumen de la bitácora (decisión y filas afectadas):")
print(f"1. Nombres en español: {total_filas_limpias:,} filas (todas las tablas limpias)")
print(f"2. Tipos de dato: {filas_con_tipos:,} filas de origen")
print(
    f"3. Productos: {productos_sin_categoria:,} sin categoría -> sin_categoria; "
    f"categoria_ingles en {filas_limpias['productos']:,} "
    f"({productos_traducidos:,} traducidas, {productos_original:,} conservan original: "
    f"{productos_sin_categoria:,} sin_categoria + {productos_sin_traduccion_conservados:,} sin traducción)"
)
print(f"4. Reseñas: {filas_resenas_eliminadas:,} filas eliminadas ({filas_crudas['resenas']:,} -> {filas_limpias['resenas']:,})")
print(f"5. Pagos: {filas_pagos_reducidas:,} filas menos ({filas_crudas['pagos']:,} -> {filas_limpias['pagos']:,})")
print(
    f"6. Clientes/vendedores: clientes ciudad {clientes_ciudad_cambios:,}, estado {clientes_estado_cambios:,}; "
    f"vendedores ciudad {vendedores_ciudad_cambios:,}, estado {vendedores_estado_cambios:,}; "
    f"id_cliente_unico en {filas_limpias['clientes']:,} filas"
)
print(
    f"7. Fechas inconsistentes: {total_inconsistentes:,} pedidos marcados "
    f"(despacho<compra {despacho_antes_compra:,}; entrega<despacho {entrega_antes_despacho:,})"
)
con.close()
