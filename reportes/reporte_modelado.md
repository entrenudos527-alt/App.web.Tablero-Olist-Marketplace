# Reporte de modelado — esquema estrella

- **Fecha y hora de ejecución:** 2026-12-19 12:22:36
- **Script:** `pipeline/04_modelar.py`
- **Base de datos:** `olist.duckdb`
- **Esquema construido:** `estrella`
- **Fuente de datos:** únicamente el esquema `limpio` (los esquemas `crudo` y `limpio` no se modificaron)
- **Resultado general del modelado:** **APROBADO**

## Descripción del modelo estrella

Se construyó un modelo estrella con una tabla de hechos (`hechos_ventas`) y cinco dimensiones (`dim_clientes`, `dim_productos`, `dim_vendedores`, `dim_fecha` y `dim_pedido`) en el esquema `estrella`. Todas las tablas y columnas usan nombres en español, en minúscula y sin tildes.

**Grano de `hechos_ventas`:** un producto (ítem) dentro de un pedido, identificado por la clave compuesta `(id_pedido, numero_item)`. La tabla tiene exactamente una fila por cada fila de `limpio.items` (112,650 filas), sin aumentos ni pérdidas por uniones.

**Decisión sobre pagos y reseñas:** no se unieron `limpio.pagos` ni `limpio.resenas` a `hechos_ventas`, para no duplicar filas ni importes por ítem. Los atributos de pago y la calificación viven en `dim_pedido`, que tiene una fila por pedido. `total_pagado`, `n_pagos` y `calificacion` pertenecen al grano pedido y se repetirían si se consultan después de unir `dim_pedido` a `hechos_ventas`; no deben sumarse en esa unión.

`hechos_ventas` conserva `fecha_compra` con tipo TIMESTAMP (igual que `limpio.pedidos`) y agrega la columna `fecha` (DATE) como clave hacia `dim_fecha`. La métrica derivada `total_item = precio + flete` fue verificada en todas las filas.

Tablas del modelo:

- **`estrella.hechos_ventas`** (112,650 filas): Tabla de hechos del modelo. Grano: un producto (ítem) dentro de un pedido; una fila por cada fila de `limpio.items`. Contiene las métricas de precio, flete y total del ítem y las claves hacia las cinco dimensiones. No se unieron pagos ni reseñas a esta tabla para evitar duplicar filas o importes.
- **`estrella.dim_clientes`** (99,441 filas): Dimensión de clientes en el ámbito del pedido (`id_cliente` es único). Conserva `id_cliente_unico` para identificar a la persona, que puede tener varios pedidos y por tanto no es clave única.
- **`estrella.dim_productos`** (32,951 filas): Dimensión de productos. Una fila por producto; incluye categoría original, categoría en inglés y las características disponibles en `limpio.productos`, conservando sus tipos originales.
- **`estrella.dim_vendedores`** (3,095 filas): Dimensión de vendedores. Una fila por vendedor, con la ubicación normalizada.
- **`estrella.dim_fecha`** (774 filas): Dimensión de calendario. Un día por fila, generado con `generate_series` desde la fecha mínima hasta la máxima de compra de `limpio.pedidos`.
- **`estrella.dim_pedido`** (99,441 filas): Dimensión de pedidos. Una fila por pedido con atributos y métricas a nivel de pedido (estado, pago principal, total pagado, número de pagos, calificación y señales de entrega/fecha). `total_pagado`, `n_pagos` y `calificacion` son del grano pedido: no deben sumarse después de unir esta dimensión a `hechos_ventas`.

## Tablas creadas, columnas y tipos

### `estrella.hechos_ventas`

Tabla de hechos del modelo. Grano: un producto (ítem) dentro de un pedido; una fila por cada fila de `limpio.items`. Contiene las métricas de precio, flete y total del ítem y las claves hacia las cinco dimensiones. No se unieron pagos ni reseñas a esta tabla para evitar duplicar filas o importes.

| # | Columna | Tipo | Descripción |
|---:|---|---|---|
| 1 | `id_pedido` | `VARCHAR` | Identificador del pedido. Parte de la clave del grano y clave foránea lógica hacia `dim_pedido.id_pedido`. |
| 2 | `numero_item` | `INTEGER` | Número consecutivo del ítem dentro del pedido. Parte de la clave del grano. |
| 3 | `id_cliente` | `VARCHAR` | Identificador del cliente del pedido. Clave foránea lógica hacia `dim_clientes.id_cliente`. |
| 4 | `id_producto` | `VARCHAR` | Identificador del producto. Clave foránea lógica hacia `dim_productos.id_producto`. |
| 5 | `id_vendedor` | `VARCHAR` | Identificador del vendedor del ítem. Clave foránea lógica hacia `dim_vendedores.id_vendedor`. |
| 6 | `fecha_compra` | `TIMESTAMP` | Fecha y hora de compra del pedido, con el tipo TIMESTAMP de `limpio.pedidos`. |
| 7 | `fecha` | `DATE` | Fecha calendario de compra (`CAST(fecha_compra AS DATE)`). Clave foránea lógica hacia `dim_fecha.fecha`. |
| 8 | `precio` | `DECIMAL(12,2)` | Precio del ítem (`limpio.items.precio`), DECIMAL(12,2). |
| 9 | `flete` | `DECIMAL(12,2)` | Valor del flete del ítem (`limpio.items.flete`), DECIMAL(12,2). |
| 10 | `total_item` | `DECIMAL(12,2)` | Métrica derivada: `precio + flete` del ítem, DECIMAL(12,2). |
| 11 | `estado` | `VARCHAR` | Estado del pedido al que pertenece el ítem (`limpio.pedidos.estado`). |

### `estrella.dim_clientes`

Dimensión de clientes en el ámbito del pedido (`id_cliente` es único). Conserva `id_cliente_unico` para identificar a la persona, que puede tener varios pedidos y por tanto no es clave única.

| # | Columna | Tipo | Descripción |
|---:|---|---|---|
| 1 | `id_cliente` | `VARCHAR` | Clave primaria. Identificador del cliente en el ámbito del pedido (`customer_id`). |
| 2 | `id_cliente_unico` | `VARCHAR` | Identificador de la persona (`customer_unique_id`); puede repetirse en varios pedidos, no es clave única. |
| 3 | `prefijo_codigo_postal` | `VARCHAR` | Prefijo del código postal del cliente. |
| 4 | `ciudad` | `VARCHAR` | Ciudad normalizada del cliente (minúscula y sin espacios sobrantes). |
| 5 | `estado` | `VARCHAR` | Estado (unidad federativa) del cliente en mayúscula. |

### `estrella.dim_productos`

Dimensión de productos. Una fila por producto; incluye categoría original, categoría en inglés y las características disponibles en `limpio.productos`, conservando sus tipos originales.

| # | Columna | Tipo | Descripción |
|---:|---|---|---|
| 1 | `id_producto` | `VARCHAR` | Clave primaria. Identificador del producto. |
| 2 | `categoria` | `VARCHAR` | Categoría del producto; los productos sin categoría quedaron como `sin_categoria`. |
| 3 | `categoria_ingles` | `VARCHAR` | Categoría traducida al inglés; conserva el nombre original cuando no hay traducción. |
| 4 | `longitud_nombre` | `VARCHAR` | Longitud del nombre del producto, conservada como texto de `limpio.productos`. |
| 5 | `longitud_descripcion` | `VARCHAR` | Longitud de la descripción del producto, conservada como texto de `limpio.productos`. |
| 6 | `cantidad_fotos` | `VARCHAR` | Cantidad de fotos del producto, conservada como texto de `limpio.productos`. |
| 7 | `peso_g` | `VARCHAR` | Peso del producto en gramos, conservado como texto de `limpio.productos`. |
| 8 | `largo_cm` | `VARCHAR` | Largo del producto en centímetros, conservado como texto de `limpio.productos`. |
| 9 | `alto_cm` | `VARCHAR` | Alto del producto en centímetros, conservado como texto de `limpio.productos`. |
| 10 | `ancho_cm` | `VARCHAR` | Ancho del producto en centímetros, conservado como texto de `limpio.productos`. |

### `estrella.dim_vendedores`

Dimensión de vendedores. Una fila por vendedor, con la ubicación normalizada.

| # | Columna | Tipo | Descripción |
|---:|---|---|---|
| 1 | `id_vendedor` | `VARCHAR` | Clave primaria. Identificador del vendedor. |
| 2 | `prefijo_codigo_postal` | `VARCHAR` | Prefijo del código postal del vendedor. |
| 3 | `ciudad` | `VARCHAR` | Ciudad normalizada del vendedor. |
| 4 | `estado` | `VARCHAR` | Estado (unidad federativa) del vendedor en mayúscula. |

### `estrella.dim_fecha`

Dimensión de calendario. Un día por fila, generado con `generate_series` desde la fecha mínima hasta la máxima de compra de `limpio.pedidos`.

| # | Columna | Tipo | Descripción |
|---:|---|---|---|
| 1 | `fecha` | `DATE` | Clave primaria. Fecha calendario (DATE). |
| 2 | `anio` | `INTEGER` | Año de la fecha. |
| 3 | `trimestre` | `INTEGER` | Trimestre del año (1 a 4). |
| 4 | `mes` | `INTEGER` | Mes del año (1 a 12). |
| 5 | `dia` | `INTEGER` | Día del mes (1 a 31). |
| 6 | `dia_semana` | `INTEGER` | Día de la semana ISO (1 = lunes, 7 = domingo). |

### `estrella.dim_pedido`

Dimensión de pedidos. Una fila por pedido con atributos y métricas a nivel de pedido (estado, pago principal, total pagado, número de pagos, calificación y señales de entrega/fecha). `total_pagado`, `n_pagos` y `calificacion` son del grano pedido: no deben sumarse después de unir esta dimensión a `hechos_ventas`.

| # | Columna | Tipo | Descripción |
|---:|---|---|---|
| 1 | `id_pedido` | `VARCHAR` | Clave primaria. Identificador del pedido (una fila por pedido). |
| 2 | `estado` | `VARCHAR` | Estado del pedido (`limpio.pedidos.estado`). |
| 3 | `tipo_pago_principal` | `VARCHAR` | Tipo del pago de mayor valor del pedido; NULL si el pedido no tiene pago. |
| 4 | `total_pagado` | `DECIMAL(12,2)` | Suma de los pagos del pedido (DECIMAL(12,2)). Métrica del grano pedido: no debe sumarse después de unir esta dimensión a `hechos_ventas`, porque se repetiría por cada ítem. |
| 5 | `n_pagos` | `INTEGER` | Cantidad de pagos del pedido. Métrica del grano pedido: misma advertencia que `total_pagado`. |
| 6 | `calificacion` | `INTEGER` | Calificación de la reseña del pedido (1 a 5); NULL si el pedido no tiene reseña. Se repite por ítem si se une a `hechos_ventas`. |
| 7 | `dias_entrega` | `INTEGER` | Días entre la compra y la entrega (`fecha_entrega - fecha_compra`); NULL si el pedido no tiene fecha de entrega. |
| 8 | `entrega_tardia` | `BOOLEAN` | Verdadero si la entrega ocurrió después de la fecha estimada; falso si no hay fecha de entrega o fue a tiempo. |
| 9 | `fecha_inconsistente` | `BOOLEAN` | Verdadero si el despacho es anterior a la compra o la entrega es anterior al despacho (anomalía marcada en la limpieza). |

## Claves y relaciones entre tablas

### Claves primarias y grano

| Tabla | Clave primaria / grano | Filas |
|---|---|---:|
| `hechos_ventas` | `(id_pedido, numero_item)` — un ítem dentro de un pedido | 112,650 |
| `dim_clientes` | `id_cliente` — un cliente en el ámbito del pedido | 99,441 |
| `dim_productos` | `id_producto` — un producto | 32,951 |
| `dim_vendedores` | `id_vendedor` — un vendedor | 3,095 |
| `dim_fecha` | `fecha` — un día calendario | 774 |
| `dim_pedido` | `id_pedido` — un pedido | 99,441 |

### Relaciones (claves foráneas lógicas)

| Tabla origen | Columna | Tabla destino | Columna | Cardinalidad | Huérfanos verificados |
|---|---|---|---|---|---:|
| `hechos_ventas` | `id_pedido` | `dim_pedido` | `id_pedido` | N:1 (1 pedido : N ítems) | 0 |
| `hechos_ventas` | `id_cliente` | `dim_clientes` | `id_cliente` | N:1 (1 cliente : N ítems) | 0 |
| `hechos_ventas` | `id_producto` | `dim_productos` | `id_producto` | N:1 (1 producto : N ítems) | 0 |
| `hechos_ventas` | `id_vendedor` | `dim_vendedores` | `id_vendedor` | N:1 (1 vendedor : N ítems) | 0 |
| `hechos_ventas` | `fecha` | `dim_fecha` | `fecha` | N:1 (1 fecha : N ítems) | 0 |

Todas las relaciones son de muchos hechos a una dimensión y están respaldadas por claves únicas en la dimensión; por eso ninguna unión modifica el número de filas de `hechos_ventas`.

## Cantidad de filas por tabla

| Esquema | Tabla | Filas |
|---|---|---:|
| `estrella` | `hechos_ventas` | 112,650 |
| `estrella` | `dim_clientes` | 99,441 |
| `estrella` | `dim_productos` | 32,951 |
| `estrella` | `dim_vendedores` | 3,095 |
| `estrella` | `dim_fecha` | 774 |
| `estrella` | `dim_pedido` | 99,441 |

Total de filas del esquema `estrella`: 348,352 (incluye dimensiones y hechos; las dimensiones no se suman como medidas).

## Comparación con el esquema limpio

### Filas: `limpio.items` vs `estrella.hechos_ventas`

| Métrica | `limpio.items` | `estrella.hechos_ventas` | Diferencia | Resultado |
|---|---:|---:|---:|---|
| Cantidad de filas | 112,650 | 112,650 | +0 | OK |

### Suma de precio y flete

| Métrica | `limpio.items` | `estrella.hechos_ventas` | Diferencia | Resultado |
|---|---:|---:|---:|---|
| Suma de precio | 13,591,643.70 | 13,591,643.70 | 0.00 | OK |
| Suma de flete | 2,256,599.44 | 2,256,599.44 | 0.00 | OK |
| Suma de `total_item` vs suma de `precio + flete` | 15,848,243.14 | 15,848,243.14 | 0.00 | OK |

## Resultados de las comprobaciones realizadas

| # | Comprobación | Cifra exacta / evidencia | Resultado |
|---:|---|---|---|
| 1 | Existencia de las 6 tablas esperadas en el esquema estrella | 6/6 tablas esperadas presentes; faltan 0; sobrantes 0. | **APROBADA** |
| 2 | No quedan tablas antiguas en singular en el esquema estrella | Tablas en singular encontradas: 0 (ninguna). | **APROBADA** |
| 3 | Nombres de tablas y columnas en español, en minúscula y sin tildes | 51/51 identificadores válidos (6 tablas y 45 columnas); 0 fuera de patrón. | **APROBADA** |
| 4 | Conteo de filas de cada tabla del esquema estrella | hechos_ventas=112,650; dim_clientes=99,441; dim_productos=32,951; dim_vendedores=3,095; dim_fecha=774; dim_pedido=99,441. | **APROBADA** |
| 5 | Las dimensiones derivadas conservan todas las filas de su tabla limpia | dim_clientes=99,441 vs limpio.clientes=99,441; dim_productos=32,951 vs limpio.productos=32,951; dim_vendedores=3,095 vs limpio.vendedores=3,095; dim_pedido=99,441 vs limpio.pedidos=99,441. | **APROBADA** |
| 6 | hechos_ventas y limpio.items tienen la misma cantidad de filas | hechos_ventas=112,650; limpio.items=112,650; diferencia=0. | **APROBADA** |
| 7 | Unicidad de la clave de grano (id_pedido, numero_item) en hechos_ventas | 112,650 filas; 112,650 pares distintos; 0 pares duplicados; 0 filas con clave nula. | **APROBADA** |
| 8 | Suma de precio de hechos_ventas = suma de precio de limpio.items | hechos_ventas=13,591,643.70; limpio.items=13,591,643.70; diferencia=0.00. | **APROBADA** |
| 9 | Suma de flete de hechos_ventas = suma de flete de limpio.items | hechos_ventas=2,256,599.44; limpio.items=2,256,599.44; diferencia=0.00. | **APROBADA** |
| 10 | total_item = precio + flete en todas las filas de hechos_ventas | 112,650/112,650 filas cumplen; 0 discrepancias; suma total_item=15,848,243.14 vs suma precio+flete=15,848,243.14 (diferencia=0.00). | **APROBADA** |
| 11 | Claves únicas en cada dimensión (sin duplicados ni nulos) | dim_clientes.id_cliente: 99,441 filas, 99,441 distintos, 0 duplicados, 0 nulos; dim_productos.id_producto: 32,951 filas, 32,951 distintos, 0 duplicados, 0 nulos; dim_vendedores.id_vendedor: 3,095 filas, 3,095 distintos, 0 duplicados, 0 nulos; dim_fecha.fecha: 774 filas, 774 distintos, 0 duplicados, 0 nulos; dim_pedido.id_pedido: 99,441 filas, 99,441 distintos, 0 duplicados, 0 nulos. | **APROBADA** |
| 12 | Integridad de relaciones: 0 filas de hechos_ventas sin coincidencia en dim_clientes, dim_productos, dim_vendedores, dim_fecha y dim_pedido | sin cliente=0; sin producto=0; sin vendedor=0; sin fecha=0; sin pedido=0; total huérfanos=0. | **APROBADA** |
| 13 | Todos los id_pedido e id_cliente de hechos_ventas provienen de pedidos válidos y coinciden en fecha, fecha_compra y estado | id_pedido inexistente en limpio.pedidos=0; id_cliente distinto=0; fecha_compra distinta=0; fecha distinta=0; estado distinto=0. | **APROBADA** |
| 14 | Unir hechos_ventas con cada dimensión (LEFT JOIN) no aumenta ni disminuye filas | dim_clientes: 112,650 filas (diferencia +0); dim_productos: 112,650 filas (diferencia +0); dim_vendedores: 112,650 filas (diferencia +0); dim_fecha: 112,650 filas (diferencia +0); dim_pedido: 112,650 filas (diferencia +0); esperado=112,650. | **APROBADA** |
| 15 | Unir hechos_ventas con todas las dimensiones a la vez no aumenta ni disminuye filas | Resultado de la unión múltiple=112,650; hechos_ventas=112,650; diferencia=+0. | **APROBADA** |
| 16 | dim_fecha cubre todos los días del rango de compras y todas las fechas de los hechos | dim_fecha: 2016-09-04 a 2018-10-17, 774 días (esperados 774); limpio.pedidos: 2016-09-04 a 2018-10-17; hechos_ventas: 2016-09-04 a 2018-09-03, 616 fechas distintas; fechas de hechos sin dim_fecha=0 (0 filas). | **APROBADA** |
| 17 | Los esquemas crudo y limpio permanecen intactos (huellas antes y después) | 15/15 tablas con huella idéntica (columnas, filas, suma de hash y xor); 0 tablas modificadas; alteradas: 0. | **APROBADA** |

### Detalle de claves en dimensiones

| Tabla | Clave | Filas | Valores distintos | Duplicados | Nulos | Resultado |
|---|---|---:|---:|---:|---:|---|
| `dim_clientes` | `id_cliente` | 99,441 | 99,441 | 0 | 0 | **APROBADA** |
| `dim_productos` | `id_producto` | 32,951 | 32,951 | 0 | 0 | **APROBADA** |
| `dim_vendedores` | `id_vendedor` | 3,095 | 3,095 | 0 | 0 | **APROBADA** |
| `dim_fecha` | `fecha` | 774 | 774 | 0 | 0 | **APROBADA** |
| `dim_pedido` | `id_pedido` | 99,441 | 99,441 | 0 | 0 | **APROBADA** |

### Detalle de uniones sin cambio de filas

| Unión | Filas resultantes | Esperado (`hechos_ventas`) | Diferencia | Resultado |
|---|---:|---:|---:|---|
| `hechos_ventas` LEFT JOIN `dim_clientes` | 112,650 | 112,650 | +0 | **APROBADA** |
| `hechos_ventas` LEFT JOIN `dim_productos` | 112,650 | 112,650 | +0 | **APROBADA** |
| `hechos_ventas` LEFT JOIN `dim_vendedores` | 112,650 | 112,650 | +0 | **APROBADA** |
| `hechos_ventas` LEFT JOIN `dim_fecha` | 112,650 | 112,650 | +0 | **APROBADA** |
| `hechos_ventas` LEFT JOIN `dim_pedido` | 112,650 | 112,650 | +0 | **APROBADA** |
| `hechos_ventas` LEFT JOIN con las cinco dimensiones a la vez | 112,650 | 112,650 | +0 | **APROBADA** |

### Detalle de huérfanos en `hechos_ventas`

| Dimensión | Columna de enlace | Filas sin coincidencia |
|---|---|---:|
| `dim_clientes` | `id_cliente` | 0 |
| `dim_productos` | `id_producto` | 0 |
| `dim_vendedores` | `id_vendedor` | 0 |
| `dim_fecha` | `fecha` | 0 |
| `dim_pedido` | `id_pedido` | 0 |
| **Total** | — | **0** |

## Verificación de integridad de `crudo` y `limpio`

Antes de construir el esquema `estrella` y después de terminar todas las consultas se calcularon huellas de cada tabla de `crudo` y `limpio`: lista de columnas, cantidad de filas, suma de `hash` de las filas y `bit_xor` del `hash`. Todas las huellas coinciden, lo que confirma que esas tablas no fueron modificadas.

| Esquema | Tabla | Filas antes | Filas después | Suma hash (antes) | Suma hash (después) | Xor (antes) | Xor (después) | Resultado |
|---|---|---:|---:|---|---|---|---|---|
| `crudo` | `clientes` | 99,441 | 99,441 | `915652290320811785935794` | `915652290320811785935794` | `12441906540171905270` | `12441906540171905270` | SÍ (igual) |
| `crudo` | `items` | 112,650 | 112,650 | `1036782177389633632170320` | `1036782177389633632170320` | `14362042584080427864` | `14362042584080427864` | SÍ (igual) |
| `crudo` | `pagos` | 103,886 | 103,886 | `957886642624627472842795` | `957886642624627472842795` | `3988946908545906193` | `3988946908545906193` | SÍ (igual) |
| `crudo` | `pedidos` | 99,441 | 99,441 | `916091507088711689953781` | `916091507088711689953781` | `4371881704744847667` | `4371881704744847667` | SÍ (igual) |
| `crudo` | `productos` | 32,951 | 32,951 | `304315461241678341834873` | `304315461241678341834873` | `13200206206156150195` | `13200206206156150195` | SÍ (igual) |
| `crudo` | `resenas` | 99,224 | 99,224 | `915908132491236112600111` | `915908132491236112600111` | `1508407054879828289` | `1508407054879828289` | SÍ (igual) |
| `crudo` | `traduccion` | 71 | 71 | `602952279695560033293` | `602952279695560033293` | `10243383086726247725` | `10243383086726247725` | SÍ (igual) |
| `crudo` | `vendedores` | 3,095 | 3,095 | `28779930235418050033001` | `28779930235418050033001` | `16821971007504286769` | `16821971007504286769` | SÍ (igual) |
| `limpio` | `clientes` | 99,441 | 99,441 | `915652290320811785935794` | `915652290320811785935794` | `12441906540171905270` | `12441906540171905270` | SÍ (igual) |
| `limpio` | `items` | 112,650 | 112,650 | `1041601203081567712576696` | `1041601203081567712576696` | `12742455241769726104` | `12742455241769726104` | SÍ (igual) |
| `limpio` | `pagos` | 99,440 | 99,440 | `915850129720356700404419` | `915850129720356700404419` | `15168312457641005287` | `15168312457641005287` | SÍ (igual) |
| `limpio` | `pedidos` | 99,441 | 99,441 | `917775952417372333488670` | `917775952417372333488670` | `4372225607798488994` | `4372225607798488994` | SÍ (igual) |
| `limpio` | `productos` | 32,951 | 32,951 | `304704850327984346052482` | `304704850327984346052482` | `17265919871659950740` | `17265919871659950740` | SÍ (igual) |
| `limpio` | `resenas` | 98,673 | 98,673 | `911071450932226909610410` | `911071450932226909610410` | `12560460911527912426` | `12560460911527912426` | SÍ (igual) |
| `limpio` | `vendedores` | 3,095 | 3,095 | `28760346281016970419886` | `28760346281016970419886` | `5510490120481738840` | `5510490120481738840` | SÍ (igual) |

## Observaciones y problemas encontrados

- **Pedidos sin ítems:** 775 pedidos de `limpio.pedidos` (99,441 en total) no tienen filas en `limpio.items` y por tanto no generan filas en `hechos_ventas`. La tabla de hechos cubre 98,666 pedidos distintos; esos 775 pedidos siguen presentes en `dim_pedido`.
- **Pedidos con varios ítems:** 9,803 pedidos tienen más de un ítem (máximo 21 ítems en un pedido). Un pedido aparece en varias filas de `hechos_ventas`, una por ítem; al unir `dim_pedido` a `hechos_ventas`, `total_pagado`, `n_pagos` y `calificacion` se repiten por cada ítem y no deben sumarse en esa unión.
- **Pagos:** `limpio.pagos` tiene 99,440 filas (agregadas por pedido desde 103,886 filas crudas, decisión 5 de la bitácora). Hay 1 pedido sin pago; en `dim_pedido` quedan 1 fila con `total_pagado`, `n_pagos` y `tipo_pago_principal` en NULL. Este pedido no genera fila en `limpio.pagos`.
- **Reseñas:** `limpio.resenas` tiene 98,673 filas (una por pedido; se deduplicaron desde 99,224 filas crudas, decisión 4 de la bitácora). Hay 768 pedidos sin reseña; en `dim_pedido` quedan 768 filas con `calificacion` NULL. La reseña no se unió a `hechos_ventas`.
- **Productos sin categoría:** 610 productos tienen `categoria = 'sin_categoria'` en `dim_productos` (decisión 3 de la bitácora). Según la bitácora y el reporte de validación, 2 categorías (13 productos: `pc_gamer` y `portateis_cozinha_e_preparadores_de_alimentos`) no tienen traducción y conservan su nombre original en `categoria_ingles`.
- **Fechas inconsistentes:** 189 pedidos tienen `fecha_inconsistente = verdadero` en `dim_pedido` (decisión 7 de la bitácora); no se eliminaron pedidos ni ítems por esta anomalía.
- **`id_cliente_unico` no es clave única:** en `dim_clientes` hay 99,441 filas y 96,096 valores distintos de `id_cliente_unico`. La clave primaria de la dimensión es `id_cliente` (ámbito pedido), no `id_cliente_unico`.
- **Tipos de las características de producto:** en `dim_productos`, las columnas `longitud_nombre`, `longitud_descripcion`, `cantidad_fotos`, `peso_g`, `largo_cm`, `alto_cm` y `ancho_cm` conservan el tipo VARCHAR de `limpio.productos`; no se convirtieron ni se inventaron valores. Si se requieren como números, la conversión debe hacerse de forma explícita en el análisis.
- **`estado` duplicado por diseño:** `estado` está en `hechos_ventas` (requisito del modelo) y también en `dim_pedido`. Ambas columnas provienen de `limpio.pedidos.estado` y coinciden en el 100% de las filas; en los análisis debe elegirse una sola fuente para evitar redundancia.
- **Migración de nombres:** el script aplica `DROP TABLE IF EXISTS` sobre `dim_cliente`, `dim_producto` y `dim_vendedor`; en esta ejecución no había tablas obsoletas en singular y el esquema queda únicamente con los nombres en plural `dim_clientes`, `dim_productos` y `dim_vendedores`.
- **Observación de reejecución:** el script usa `CREATE OR REPLACE TABLE` (y `DROP TABLE IF EXISTS` solo para los nombres antiguos en singular) por lo que puede ejecutarse de nuevo sin errores y produce el mismo esquema.

## Diagrama del modelo estrella

```mermaid
erDiagram
    dim_clientes ||--o{ hechos_ventas : "id_cliente"
    dim_productos ||--o{ hechos_ventas : "id_producto"
    dim_vendedores ||--o{ hechos_ventas : "id_vendedor"
    dim_fecha ||--o{ hechos_ventas : "fecha"
    dim_pedido ||--o{ hechos_ventas : "id_pedido"
```

Representación ASCII:

```text
                         +------------------+
                         |   dim_clientes   |
                         +------------------+
                                  | 1
                                  | N
+------------------+     +------------------+     +------------------+
|  dim_productos   | 1:N |  hechos_ventas   | N:1 |  dim_vendedores  |
+------------------+-----+------------------+-----+------------------+
                         |  grano: (id_pedido, numero_item)
                         |
             +-----------+-----------+
             | 1                     | 1
             | N                     | N
   +------------------+      +------------------+
   |    dim_fecha     |      |    dim_pedido    |
   +------------------+      +------------------+
```

## Resultado general

- **Total de comprobaciones realizadas:** 17
- **Comprobaciones aprobadas:** 17
- **Comprobaciones fallidas:** 0
- **Resultado general del modelado:** **APROBADO**

Todas las comprobaciones pasaron: el esquema `estrella` es consistente con `limpio.items` en filas, suma de precio y suma de flete; las claves de las dimensiones son únicas; no hay huérfanos; las uniones no alteran el número de filas; y los esquemas `crudo` y `limpio` permanecieron intactos.

