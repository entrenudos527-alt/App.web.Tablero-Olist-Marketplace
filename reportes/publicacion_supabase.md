# Publicación en Supabase

- **Fecha de publicación:** 2026-12-19 12:50:24
- **Duración total:** 55.4 segundos
- **Origen:** esquema `estrella` de `olist.duckdb` (solo lectura)
- **Destino:** esquema `estrella` de Supabase (PostgreSQL)
- **Script:** `pipeline/05_publicar_supabase.py`
- **Resultado general:** **APROBADA**

## Tabla comparativa

| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |
|---|---:|---:|---|
| `dim_clientes` | 99,441 | 99,441 | SÍ |
| `dim_productos` | 32,951 | 32,951 | SÍ |
| `dim_vendedores` | 3,095 | 3,095 | SÍ |
| `dim_fecha` | 774 | 774 | SÍ |
| `dim_pedido` | 99,441 | 99,441 | SÍ |
| `hechos_ventas` | 112,650 | 112,650 | SÍ |

## Suma de precio de `hechos_ventas`

| Métrica | DuckDB | Supabase | Coincide |
|---|---:|---:|---|
| Suma de `precio` | 13,591,643.70 | 13,591,643.70 | SÍ |

## Llaves e índices creados

- **Claves primarias:** `dim_clientes` (`id_cliente`); `dim_productos` (`id_producto`); `dim_vendedores` (`id_vendedor`); `dim_fecha` (`fecha`); `dim_pedido` (`id_pedido`).
- **Índices en `hechos_ventas`:** `fecha_compra`, `id_pedido`, `id_cliente`, `id_producto`, `id_vendedor`.

## Notas

- Las tablas se publicaron con los nombres reales del esquema `estrella` de `olist.duckdb` (en el modelo actual: `dim_clientes`, `dim_productos`, `dim_vendedores`, `dim_fecha`, `dim_pedido`, `hechos_ventas`).
- La carga se realizó por lotes de 5.000 filas con `execute_values`; los valores NaN/NaT se convirtieron en NULL.
- No se creó ningún objeto en el esquema `public`; todo quedó en el esquema `estrella`.
- La cadena de conexión no se incluye en este informe.
