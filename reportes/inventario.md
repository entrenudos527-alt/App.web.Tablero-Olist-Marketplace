# Inventario de calidad de la capa cruda

Generado por `pipeline/01_perfilar.py` a partir de los 8 CSV de `Insumos/`.

## a) Tablas de la capa cruda

| Tabla | Archivo | Filas | Columnas |
|---|---|---:|---:|
| `pedidos` | `olist_orders_dataset.csv` | 99,441 | 8 |
| `items` | `olist_order_items_dataset.csv` | 112,650 | 7 |
| `pagos` | `olist_order_payments_dataset.csv` | 103,886 | 5 |
| `resenas` | `olist_order_reviews_dataset.csv` | 99,224 | 7 |
| `clientes` | `olist_customers_dataset.csv` | 99,441 | 5 |
| `productos` | `olist_products_dataset.csv` | 32,951 | 9 |
| `vendedores` | `olist_sellers_dataset.csv` | 3,095 | 4 |
| `traduccion` | `product_category_name_translation.csv` | 71 | 2 |

Nota: todas las columnas se cargaron como texto. `resenas` contiene saltos de línea dentro de los comentarios, por lo que sus filas reales son las reportadas por DuckDB.

## b) Hallazgos

- **Productos sin categoría:** 610 productos tienen `product_category_name` nulo o vacío.
- **Review IDs repetidos en `resenas`:** 789 valores de `review_id` aparecen más de una vez (814 filas adicionales sobre el total de `review_id` únicos).
- **Pedidos con más de una reseña:** 547 pedidos tienen más de una fila en `resenas`.
- **Pedidos sin ningún producto en `items`:** 775 pedidos no tienen ítems.
- **Pedidos sin ningún pago:** 1 pedido no tiene pagos.
- **Categorías de producto que no aparecen en `traduccion`:** 2 categorías, que afectan a 13 productos: `pc_gamer` (3), `portateis_cozinha_e_preparadores_de_alimentos` (10).
- **Pedidos con fecha de entrega anterior a la compra:** 0 pedidos.
- **Pedidos con fecha de entrega anterior a la aprobación:** 61 pedidos.
- **Ciudades de vendedores mal escritas (con barra, coma o números):** 19 ciudades distintas. 10 ejemplos:
  - `4482255` (1 vendedor)
  - `auriflama/sp` (1 vendedor)
  - `barbacena/ minas gerais` (1 vendedor)
  - `carapicuiba / sao paulo` (1 vendedor)
  - `cariacica / es` (1 vendedor)
  - `jacarei / sao paulo` (1 vendedor)
  - `maua/sao paulo` (1 vendedor)
  - `mogi das cruzes / sp` (1 vendedor)
  - `novo hamburgo, rio grande do sul, brasil` (1 vendedor)
  - `pinhais/pr` (1 vendedor)
- **Clientes únicos vs `customer_id`:** 96,096 `customer_unique_id` únicos frente a 99,441 `customer_id` únicos en 99,441 filas de `clientes`.

