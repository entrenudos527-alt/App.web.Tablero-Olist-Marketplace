# Bitácora de limpieza

Generado por `pipeline/02_limpiar.py` leyendo únicamente el esquema `crudo`.
Se aplicaron exactamente las 7 decisiones indicadas. No se eliminaron filas de `pedidos` ni de `items`.

## Decisiones aplicadas

| # | Decisión | Tabla | Columna(s) | Qué se hizo | Por qué | Filas afectadas |
|---|---|---|---|---|---|---:|
| 1 | Nombres en español | 7 tablas del esquema limpio | `id_pedido`, `id_cliente`, `id_producto`, `id_vendedor`, `precio`, `flete`, `estado`, etc. | Se renombraron las columnas al español, en minúscula y sin tildes. | Cumplir la convención de nombres del proyecto y facilitar el análisis. | 545,691 (todas las filas de las 7 tablas limpias) |
| 2 | Tipos de dato | `pedidos`, `items`, `pagos`, `resenas` | fechas, `precio`, `flete`, `total_pagado`, `calificacion`, `numero_item` | Las fechas pasaron a TIMESTAMP; precio, flete y valor del pago a DECIMAL(12,2); calificación y número de ítem a entero. | Dejar las columnas listas para cálculos y comparaciones en el tablero. | 415,201 filas de origen (pedidos 99,441; items 112,650; pagos 103,886; resenas 99,224) |
| 3 | Productos sin categoría y traducción | `productos` | `categoria`, `categoria_ingles` | Los productos sin categoría quedaron con `sin_categoria`; se agregó `categoria_ingles` desde `traduccion`, conservando el nombre original cuando no hay traducción. | Evitar categorías vacías y disponer del nombre en inglés. | 610 filas con categoría reemplazada; `categoria_ingles` en 32,951 filas (32,328 traducidas y 623 conservan el original: 610 `sin_categoria` y 13 sin traducción) |
| 4 | Reseñas únicas por pedido | `resenas` | `id_pedido`, `calificacion`, `fecha_creacion`, `fecha_respuesta` | Se dejó una sola fila por pedido conservando la reseña con `fecha_respuesta` más reciente. | Eliminar duplicados por pedido antes de unir reseñas a hechos. | 551 filas eliminadas (99,224 pasan a 98,673) |
| 5 | Pagos agregados por pedido | `pagos` | `id_pedido`, `total_pagado`, `n_pagos`, `tipo_pago_principal` | Se agrupó por pedido: suma de pagos, cantidad de pagos y tipo del pago de mayor valor. | Permitir unir pagos con pedidos sin multiplicar filas. | 103,886 filas agregadas en 99,440 (4,446 filas menos) |
| 6 | Normalización de clientes y vendedores | `clientes`, `vendedores` | `ciudad`, `estado`, `id_cliente_unico` | Ciudad en minúscula y sin espacios sobrantes; estado en mayúscula. En vendedores se conservó solo el texto anterior a barra, coma o barra invertida. En clientes se conservó `customer_unique_id` como `id_cliente_unico`. | Unificar la geografía y evitar valores sucios en dimensiones. | clientes: 0 ciudades y 0 estados cambiados, `id_cliente_unico` en 99,441 filas; vendedores: 21 ciudades y 0 estados cambiados |
| 7 | Marcar fechas inconsistentes | `pedidos` | `fecha_inconsistente` | Se marcó verdadero si `fecha_despacho` es anterior a `fecha_compra` o `fecha_entrega` es anterior a `fecha_despacho`; los pedidos no se borraron. | Conservar los pedidos anómalos para revisión sin perder información. | 189 pedidos marcados (despacho anterior a compra: 166; entrega anterior a despacho: 23) |

## Filas resultantes del esquema limpio

| Tabla | Filas |
|---|---:|
| `pedidos` | 99,441 |
| `items` | 112,650 |
| `pagos` | 99,440 |
| `resenas` | 98,673 |
| `productos` | 32,951 |
| `clientes` | 99,441 |
| `vendedores` | 3,095 |

