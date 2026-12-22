from pathlib import Path
import sys

import duckdb

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RAIZ = Path(__file__).resolve().parent.parent
INSUMOS = RAIZ / "Insumos"
REPORTES = RAIZ / "reportes"
REPORTES.mkdir(exist_ok=True)
DB = RAIZ / "olist.duckdb"

TABLAS = {
    "pedidos": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "pagos": "olist_order_payments_dataset.csv",
    "resenas": "olist_order_reviews_dataset.csv",
    "clientes": "olist_customers_dataset.csv",
    "productos": "olist_products_dataset.csv",
    "vendedores": "olist_sellers_dataset.csv",
    "traduccion": "product_category_name_translation.csv",
}

# Se crea (o reemplaza) la base con los tres esquemas y se carga el crudo.
if DB.exists():
    DB.unlink()

con = duckdb.connect(str(DB))
for esquema in ("crudo", "limpio", "estrella"):
    con.execute(f"CREATE SCHEMA {esquema}")

for tabla, archivo in TABLAS.items():
    ruta = (INSUMOS / archivo).as_posix().replace("'", "''")
    con.execute(
        f"CREATE TABLE crudo.{tabla} AS "
        f"SELECT * FROM read_csv_auto('{ruta}', header=true, all_varchar=true, normalize_names=false)"
    )


def escalar(sql):
    return con.execute(sql).fetchone()[0]


# Inventario de tablas crudas
filas_tablas = []
for tabla, archivo in TABLAS.items():
    filas = escalar(f"SELECT COUNT(*) FROM crudo.{tabla}")
    columnas = len(con.execute(f"DESCRIBE crudo.{tabla}").fetchall())
    filas_tablas.append((tabla, archivo, filas, columnas))

# Hallazgos solicitados
productos_sin_categoria = escalar(
    "SELECT COUNT(*) FROM crudo.productos "
    "WHERE product_category_name IS NULL OR trim(product_category_name) = ''"
)

review_ids_repetidos = escalar(
    "SELECT COUNT(*) FROM ("
    "  SELECT review_id FROM crudo.resenas GROUP BY review_id HAVING COUNT(*) > 1"
    ")"
)
filas_review_extra = escalar(
    "SELECT COUNT(*) - COUNT(DISTINCT review_id) FROM crudo.resenas"
)
pedidos_mas_de_una_resena = escalar(
    "SELECT COUNT(*) FROM ("
    "  SELECT order_id FROM crudo.resenas GROUP BY order_id HAVING COUNT(*) > 1"
    ")"
)

pedidos_sin_items = escalar(
    "SELECT COUNT(*) FROM crudo.pedidos p "
    "WHERE NOT EXISTS (SELECT 1 FROM crudo.items i WHERE i.order_id = p.order_id)"
)
pedidos_sin_pago = escalar(
    "SELECT COUNT(*) FROM crudo.pedidos p "
    "WHERE NOT EXISTS (SELECT 1 FROM crudo.pagos g WHERE g.order_id = p.order_id)"
)

categorias_sin_traduccion = con.execute(
    "SELECT p.product_category_name, COUNT(*) AS productos "
    "FROM crudo.productos p "
    "WHERE p.product_category_name IS NOT NULL "
    "  AND trim(p.product_category_name) <> '' "
    "  AND NOT EXISTS ("
    "    SELECT 1 FROM crudo.traduccion t "
    "    WHERE t.product_category_name = p.product_category_name"
    "  ) "
    "GROUP BY p.product_category_name ORDER BY p.product_category_name"
).fetchall()
productos_en_categorias_sin_traduccion = sum(n for _, n in categorias_sin_traduccion)

entrega_antes_compra = escalar(
    "SELECT COUNT(*) FROM crudo.pedidos "
    "WHERE order_delivered_customer_date IS NOT NULL "
    "  AND trim(order_delivered_customer_date) <> '' "
    "  AND order_purchase_timestamp IS NOT NULL "
    "  AND trim(order_purchase_timestamp) <> '' "
    "  AND CAST(order_delivered_customer_date AS TIMESTAMP) "
    "      < CAST(order_purchase_timestamp AS TIMESTAMP)"
)
entrega_antes_aprobacion = escalar(
    "SELECT COUNT(*) FROM crudo.pedidos "
    "WHERE order_delivered_customer_date IS NOT NULL "
    "  AND trim(order_delivered_customer_date) <> '' "
    "  AND order_approved_at IS NOT NULL "
    "  AND trim(order_approved_at) <> '' "
    "  AND CAST(order_delivered_customer_date AS TIMESTAMP) "
    "      < CAST(order_approved_at AS TIMESTAMP)"
)

ciudades_mal_escritas_total = escalar(
    "SELECT COUNT(DISTINCT seller_city) FROM crudo.vendedores "
    "WHERE regexp_matches(seller_city, '[/\\\\,0-9]')"
)
ejemplos_ciudades = con.execute(
    "SELECT seller_city, COUNT(*) AS vendedores "
    "FROM crudo.vendedores "
    "WHERE regexp_matches(seller_city, '[/\\\\,0-9]') "
    "GROUP BY seller_city ORDER BY seller_city LIMIT 10"
).fetchall()

clientes = con.execute(
    "SELECT COUNT(*) AS filas, COUNT(DISTINCT customer_id) AS customer_id_unicos, "
    "       COUNT(DISTINCT customer_unique_id) AS clientes_unicos "
    "FROM crudo.clientes"
).fetchone()

# Informe de inventario
lineas = []
lineas.append("# Inventario de calidad de la capa cruda")
lineas.append("")
lineas.append("Generado por `pipeline/01_perfilar.py` a partir de los 8 CSV de `Insumos/`.")
lineas.append("")
lineas.append("## a) Tablas de la capa cruda")
lineas.append("")
lineas.append("| Tabla | Archivo | Filas | Columnas |")
lineas.append("|---|---|---:|---:|")
for tabla, archivo, filas, columnas in filas_tablas:
    lineas.append(f"| `{tabla}` | `{archivo}` | {filas:,} | {columnas} |")
lineas.append("")
lineas.append("Nota: todas las columnas se cargaron como texto. `resenas` contiene saltos de línea dentro de los comentarios, por lo que sus filas reales son las reportadas por DuckDB.")
lineas.append("")
lineas.append("## b) Hallazgos")
lineas.append("")
lineas.append(
    f"- **Productos sin categoría:** {productos_sin_categoria:,} productos tienen `product_category_name` nulo o vacío."
)
lineas.append(
    f"- **Review IDs repetidos en `resenas`:** {review_ids_repetidos:,} valores de `review_id` aparecen más de una vez "
    f"({filas_review_extra:,} filas adicionales sobre el total de `review_id` únicos)."
)
lineas.append(
    f"- **Pedidos con más de una reseña:** {pedidos_mas_de_una_resena:,} pedidos tienen más de una fila en `resenas`."
)
lineas.append(
    f"- **Pedidos sin ningún producto en `items`:** {pedidos_sin_items:,} pedidos no tienen ítems."
)
lineas.append(
    f"- **Pedidos sin ningún pago:** {pedidos_sin_pago:,} "
    f"{'pedido no tiene' if pedidos_sin_pago == 1 else 'pedidos no tienen'} pagos."
)
lineas.append(
    f"- **Categorías de producto que no aparecen en `traduccion`:** "
    f"{len(categorias_sin_traduccion)} categorías, que afectan a {productos_en_categorias_sin_traduccion:,} productos: "
    + ", ".join(f"`{nombre}` ({n:,})" for nombre, n in categorias_sin_traduccion)
    + "."
)
lineas.append(
    f"- **Pedidos con fecha de entrega anterior a la compra:** {entrega_antes_compra:,} pedidos."
)
lineas.append(
    f"- **Pedidos con fecha de entrega anterior a la aprobación:** {entrega_antes_aprobacion:,} pedidos."
)
lineas.append(
    f"- **Ciudades de vendedores mal escritas (con barra, coma o números):** "
    f"{ciudades_mal_escritas_total:,} ciudades distintas. 10 ejemplos:"
)
for ciudad, n in ejemplos_ciudades:
    lineas.append(f"  - `{ciudad}` ({n:,} vendedor{'es' if n != 1 else ''})")
lineas.append(
    f"- **Clientes únicos vs `customer_id`:** {clientes[2]:,} `customer_unique_id` únicos frente a "
    f"{clientes[1]:,} `customer_id` únicos en {clientes[0]:,} filas de `clientes`."
)
lineas.append("")

(REPORTES / "inventario.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")

print("Tablas de la capa cruda:")
for tabla, archivo, filas, columnas in filas_tablas:
    print(f"- {tabla}: {filas:,} filas, {columnas} columnas ({archivo})")
print()
print("Hallazgos:")
print(f"- Productos sin categoría: {productos_sin_categoria:,}")
print(f"- Review IDs repetidos: {review_ids_repetidos:,} ({filas_review_extra:,} filas adicionales)")
print(f"- Pedidos con más de una reseña: {pedidos_mas_de_una_resena:,}")
print(f"- Pedidos sin productos en items: {pedidos_sin_items:,}")
print(f"- Pedidos sin ningún pago: {pedidos_sin_pago:,}")
print(
    "- Categorías sin traducción: "
    + ", ".join(f"{nombre} ({n})" for nombre, n in categorias_sin_traduccion)
    + f" [total {productos_en_categorias_sin_traduccion}]"
)
print(f"- Entrega anterior a la compra: {entrega_antes_compra:,}")
print(f"- Entrega anterior a la aprobación: {entrega_antes_aprobacion:,}")
print(f"- Ciudades de vendedores mal escritas: {ciudades_mal_escritas_total:,} distintas; ejemplos:")
for ciudad, n in ejemplos_ciudades:
    print(f"  - {ciudad} ({n})")
print(
    f"- Clientes únicos (customer_unique_id): {clientes[2]:,} vs customer_id únicos: {clientes[1]:,} "
    f"(filas: {clientes[0]:,})"
)
con.close()
