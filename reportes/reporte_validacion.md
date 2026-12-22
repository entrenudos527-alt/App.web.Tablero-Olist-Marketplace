# Reporte de validación de la capa limpia

- **Fecha y hora de ejecución:** 2026-12-16 17:28:14
- **Esquema validado:** `limpio` de `olist.duckdb`
- **Modo de conexión:** solo lectura (`read_only=True`), cerrada al finalizar el script.
- **Script:** `pipeline/03_validar.py`

## Resumen de reglas

| # | Descripción de la regla | Tabla y columnas evaluadas | Registros evaluados | Registros que incumplen | Resultado | Cifra exacta que demuestra el resultado |
|---|---|---|---:|---:|---|---|
| 1 | Las siete tablas del esquema limpio deben existir y sus nombres y columnas deben estar en español, en minúscula y sin tildes. | Esquema limpio: nombres de las 7 tablas y sus columnas | 7 tablas y 43 columnas (50 nombres) | 0 | **APROBADA** | 7/7 tablas esperadas y 43/43 columnas verificadas; 0 nombres fuera de minúscula/sin tildes y 0 diferencias con el esquema en español esperado. |
| 2 | Las fechas deben ser TIMESTAMP; los precios, fletes y totales pagados deben ser DECIMAL(12,2); las calificaciones y los números de ítem deben ser enteros. | pedidos (fechas), items (fecha_limite_envio, precio, flete, numero_item), resenas (calificacion, fechas), pagos (total_pagado) | 13 columnas | 0 | **APROBADA** | 13/13 columnas con el tipo esperado: 8 TIMESTAMP (fechas), 3 DECIMAL(12,2) y 2 INTEGER. |
| 3 | La tabla pedidos debe conservar las 99,441 filas originales y la tabla items las 112,650 filas originales; comprobar también contra el esquema crudo. | limpio.pedidos y limpio.items; comparación con crudo.pedidos y crudo.items | 212,091 filas (pedidos 99,441 + items 112,650) | 0 | **APROBADA** | pedidos: crudo 99,441 = limpio 99,441 = esperado 99,441; items: crudo 112,650 = limpio 112,650 = esperado 112,650. |
| 4 | No deben existir identificadores de pedido duplicados en la tabla pedidos. | limpio.pedidos.id_pedido | 99,441 filas | 0 | **APROBADA** | 99,441 filas y 99,441 id_pedido distintos; 0 valores de id_pedido duplicados. |
| 5 | La combinación de id_pedido y numero_item debe ser única en la tabla items. | limpio.items.(id_pedido, numero_item) | 112,650 filas | 0 | **APROBADA** | 112,650 filas y 112,650 pares distintos; 0 pares duplicados. |
| 6 | Todos los ítems deben estar relacionados con un pedido, un producto y un vendedor existentes; todos los pedidos deben estar relacionados con un cliente existente. | items.(id_pedido, id_producto, id_vendedor) contra pedidos, productos, vendedores; pedidos.id_cliente contra clientes.id_cliente | 112,650 items (3 relaciones) + 99,441 pedidos (1 relación) | 0 | **APROBADA** | items sin pedido: 0; sin producto: 0; sin vendedor: 0; pedidos sin cliente: 0. |
| 7 | Los precios, fletes y totales pagados no deben ser negativos; informar los valores nulos por separado. | items.precio, items.flete, pagos.total_pagado | 112,650 items (precio y flete) + 99,440 pagos (total_pagado) | 0 | **APROBADA** | negativos: precio=0, flete=0, total_pagado=0; nulos: precio=0, flete=0, total_pagado=0. |
| 8 | Las calificaciones de las reseñas deben encontrarse entre 1 y 5. | resenas.calificacion | 98,673 filas | 0 | **APROBADA** | 98,673 calificaciones evaluadas; rango observado 1 a 5; 0 fuera de 1..5. |
| 9 | La tabla resenas debe contener como máximo una reseña por pedido y conservar la reseña con la fecha de respuesta más reciente. | resenas.id_pedido, calificacion, fecha_creacion, fecha_respuesta contra crudo.resenas | 98,673 filas limpias contra 99,224 filas crudas | 0 | **APROBADA** | 0/98,673 pedidos con más de una reseña; 98,673 pedidos con reseña en limpio = 98,673 pedidos con reseña en crudo; 0 discrepancias con la reseña de fecha_respuesta más reciente. |
| 10 | La tabla pagos debe contener como máximo una fila por pedido; el total pagado y la cantidad de pagos por pedido deben coincidir con el esquema crudo. | pagos.id_pedido, total_pagado, n_pagos contra crudo.pagos | 99,440 filas limpias contra 103,886 filas crudas | 0 | **APROBADA** | 0/99,440 pedidos con más de una fila; 99,440 pedidos en limpio = 99,440 en crudo; 0 discrepancias en total_pagado o n_pagos. |
| 11 | Ningún producto debe tener categoría nula o vacía; comprobar que los 610 productos originalmente sin categoría estén como sin_categoria y que categoria_ingles conserve el nombre original cuando no exista traducción. | productos.id_producto, categoria, categoria_ingles contra crudo.productos y crudo.traduccion | 32,951 productos | 0 | **APROBADA** | categorías nulas/vacías: 0; productos sin categoría en crudo: 610 (esperado 610) = 610 con sin_categoria; categoria_ingles: 32328 traducidos y 13 sin traducción conservados (más 610 sin_categoria); discrepancias de mapeo: 0. |
| 12 | Las ciudades de clientes y vendedores deben estar en minúscula y sin espacios sobrantes; los estados en mayúscula; las ciudades de vendedores deben respetar la normalización de la bitácora. | clientes.ciudad, clientes.estado, vendedores.ciudad, vendedores.estado contra el esquema crudo | 99,441 clientes + 3,095 vendedores = 102,536 filas | 0 | **APROBADA** | incumplimientos: clientes=0, vendedores=0; cambios aplicados respecto al crudo: clientes=0, vendedores=21; todos los estados en mayúscula y ciudades normalizadas. |
| 13 | La tabla clientes debe conservar correctamente el campo id_cliente_unico; no confundirlo con id_cliente ni exigir que id_cliente_unico sea único por fila. | clientes.id_cliente, id_cliente_unico contra crudo.clientes.customer_unique_id | 99,441 filas | 0 | **APROBADA** | 99,441/99,441 filas con id_cliente_unico = customer_unique_id; 96,096 valores distintos (los duplicados están permitidos y no se comparan con id_cliente). |
| 14 | Los pedidos con fechas inconsistentes deben estar correctamente identificados por fecha_inconsistente según las dos condiciones de la bitácora, sin eliminarlos ni considerarlos automáticamente un incumplimiento. | pedidos.fecha_compra, fecha_despacho, fecha_entrega, fecha_inconsistente | 99,441 pedidos | 0 | **APROBADA** | 189 pedidos marcados (despacho anterior a compra: 166; entrega anterior a despacho: 23); 0 discrepancias lógicas; 99,441 pedidos conservados. |
| 15 | Los cambios efectuados por el limpiador deben coincidir con las siete decisiones registradas en reportes/bitacora.md. | Las 7 tablas del esquema limpio contra el esquema crudo y reportes/bitacora.md | 7 decisiones y 545,691 filas limpias | 0 | **APROBADA** | 7/7 decisiones presentes en la bitácora; 0 discrepancias de datos en las 7 decisiones; 0 filas no verificadas. |

## Detalle por regla

### Regla 1 — APROBADA

- **Descripción:** Las siete tablas del esquema limpio deben existir y sus nombres y columnas deben estar en español, en minúscula y sin tildes.
- **Tabla y columnas evaluadas:** Esquema limpio: nombres de las 7 tablas y sus columnas
- **Cantidad de registros evaluados:** 7 tablas y 43 columnas (50 nombres)
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 7/7 tablas esperadas y 43/43 columnas verificadas; 0 nombres fuera de minúscula/sin tildes y 0 diferencias con el esquema en español esperado.

### Regla 2 — APROBADA

- **Descripción:** Las fechas deben ser TIMESTAMP; los precios, fletes y totales pagados deben ser DECIMAL(12,2); las calificaciones y los números de ítem deben ser enteros.
- **Tabla y columnas evaluadas:** pedidos (fechas), items (fecha_limite_envio, precio, flete, numero_item), resenas (calificacion, fechas), pagos (total_pagado)
- **Cantidad de registros evaluados:** 13 columnas
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 13/13 columnas con el tipo esperado: 8 TIMESTAMP (fechas), 3 DECIMAL(12,2) y 2 INTEGER.

### Regla 3 — APROBADA

- **Descripción:** La tabla pedidos debe conservar las 99,441 filas originales y la tabla items las 112,650 filas originales; comprobar también contra el esquema crudo.
- **Tabla y columnas evaluadas:** limpio.pedidos y limpio.items; comparación con crudo.pedidos y crudo.items
- **Cantidad de registros evaluados:** 212,091 filas (pedidos 99,441 + items 112,650)
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** pedidos: crudo 99,441 = limpio 99,441 = esperado 99,441; items: crudo 112,650 = limpio 112,650 = esperado 112,650.

### Regla 4 — APROBADA

- **Descripción:** No deben existir identificadores de pedido duplicados en la tabla pedidos.
- **Tabla y columnas evaluadas:** limpio.pedidos.id_pedido
- **Cantidad de registros evaluados:** 99,441 filas
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 99,441 filas y 99,441 id_pedido distintos; 0 valores de id_pedido duplicados.

### Regla 5 — APROBADA

- **Descripción:** La combinación de id_pedido y numero_item debe ser única en la tabla items.
- **Tabla y columnas evaluadas:** limpio.items.(id_pedido, numero_item)
- **Cantidad de registros evaluados:** 112,650 filas
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 112,650 filas y 112,650 pares distintos; 0 pares duplicados.

### Regla 6 — APROBADA

- **Descripción:** Todos los ítems deben estar relacionados con un pedido, un producto y un vendedor existentes; todos los pedidos deben estar relacionados con un cliente existente.
- **Tabla y columnas evaluadas:** items.(id_pedido, id_producto, id_vendedor) contra pedidos, productos, vendedores; pedidos.id_cliente contra clientes.id_cliente
- **Cantidad de registros evaluados:** 112,650 items (3 relaciones) + 99,441 pedidos (1 relación)
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** items sin pedido: 0; sin producto: 0; sin vendedor: 0; pedidos sin cliente: 0.

### Regla 7 — APROBADA

- **Descripción:** Los precios, fletes y totales pagados no deben ser negativos; informar los valores nulos por separado.
- **Tabla y columnas evaluadas:** items.precio, items.flete, pagos.total_pagado
- **Cantidad de registros evaluados:** 112,650 items (precio y flete) + 99,440 pagos (total_pagado)
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** negativos: precio=0, flete=0, total_pagado=0; nulos: precio=0, flete=0, total_pagado=0.
- **Detalle:** Nulos reportados por separado: precio 0, flete 0, total_pagado 0.

### Regla 8 — APROBADA

- **Descripción:** Las calificaciones de las reseñas deben encontrarse entre 1 y 5.
- **Tabla y columnas evaluadas:** resenas.calificacion
- **Cantidad de registros evaluados:** 98,673 filas
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 98,673 calificaciones evaluadas; rango observado 1 a 5; 0 fuera de 1..5.

### Regla 9 — APROBADA

- **Descripción:** La tabla resenas debe contener como máximo una reseña por pedido y conservar la reseña con la fecha de respuesta más reciente.
- **Tabla y columnas evaluadas:** resenas.id_pedido, calificacion, fecha_creacion, fecha_respuesta contra crudo.resenas
- **Cantidad de registros evaluados:** 98,673 filas limpias contra 99,224 filas crudas
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 0/98,673 pedidos con más de una reseña; 98,673 pedidos con reseña en limpio = 98,673 pedidos con reseña en crudo; 0 discrepancias con la reseña de fecha_respuesta más reciente.

### Regla 10 — APROBADA

- **Descripción:** La tabla pagos debe contener como máximo una fila por pedido; el total pagado y la cantidad de pagos por pedido deben coincidir con el esquema crudo.
- **Tabla y columnas evaluadas:** pagos.id_pedido, total_pagado, n_pagos contra crudo.pagos
- **Cantidad de registros evaluados:** 99,440 filas limpias contra 103,886 filas crudas
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 0/99,440 pedidos con más de una fila; 99,440 pedidos en limpio = 99,440 en crudo; 0 discrepancias en total_pagado o n_pagos.

### Regla 11 — APROBADA

- **Descripción:** Ningún producto debe tener categoría nula o vacía; comprobar que los 610 productos originalmente sin categoría estén como sin_categoria y que categoria_ingles conserve el nombre original cuando no exista traducción.
- **Tabla y columnas evaluadas:** productos.id_producto, categoria, categoria_ingles contra crudo.productos y crudo.traduccion
- **Cantidad de registros evaluados:** 32,951 productos
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** categorías nulas/vacías: 0; productos sin categoría en crudo: 610 (esperado 610) = 610 con sin_categoria; categoria_ingles: 32328 traducidos y 13 sin traducción conservados (más 610 sin_categoria); discrepancias de mapeo: 0.

### Regla 12 — APROBADA

- **Descripción:** Las ciudades de clientes y vendedores deben estar en minúscula y sin espacios sobrantes; los estados en mayúscula; las ciudades de vendedores deben respetar la normalización de la bitácora.
- **Tabla y columnas evaluadas:** clientes.ciudad, clientes.estado, vendedores.ciudad, vendedores.estado contra el esquema crudo
- **Cantidad de registros evaluados:** 99,441 clientes + 3,095 vendedores = 102,536 filas
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** incumplimientos: clientes=0, vendedores=0; cambios aplicados respecto al crudo: clientes=0, vendedores=21; todos los estados en mayúscula y ciudades normalizadas.

### Regla 13 — APROBADA

- **Descripción:** La tabla clientes debe conservar correctamente el campo id_cliente_unico; no confundirlo con id_cliente ni exigir que id_cliente_unico sea único por fila.
- **Tabla y columnas evaluadas:** clientes.id_cliente, id_cliente_unico contra crudo.clientes.customer_unique_id
- **Cantidad de registros evaluados:** 99,441 filas
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 99,441/99,441 filas con id_cliente_unico = customer_unique_id; 96,096 valores distintos (los duplicados están permitidos y no se comparan con id_cliente).

### Regla 14 — APROBADA

- **Descripción:** Los pedidos con fechas inconsistentes deben estar correctamente identificados por fecha_inconsistente según las dos condiciones de la bitácora, sin eliminarlos ni considerarlos automáticamente un incumplimiento.
- **Tabla y columnas evaluadas:** pedidos.fecha_compra, fecha_despacho, fecha_entrega, fecha_inconsistente
- **Cantidad de registros evaluados:** 99,441 pedidos
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 189 pedidos marcados (despacho anterior a compra: 166; entrega anterior a despacho: 23); 0 discrepancias lógicas; 99,441 pedidos conservados.
- **Detalle:** Los pedidos con fecha_inconsistente = verdadero se conservan como anomalía marcada, no se eliminan ni se consideran incumplimiento por sí mismos.

### Regla 15 — APROBADA

- **Descripción:** Los cambios efectuados por el limpiador deben coincidir con las siete decisiones registradas en reportes/bitacora.md.
- **Tabla y columnas evaluadas:** Las 7 tablas del esquema limpio contra el esquema crudo y reportes/bitacora.md
- **Cantidad de registros evaluados:** 7 decisiones y 545,691 filas limpias
- **Cantidad de registros que incumplen:** 0
- **Resultado:** APROBADA
- **Cifra exacta que demuestra el resultado:** 7/7 decisiones presentes en la bitácora; 0 discrepancias de datos en las 7 decisiones; 0 filas no verificadas.
- **Detalle:** Decisión 1. Nombres en español: 0 discrepancias.
- **Detalle:** Decisión 2. Tipos de dato: 0 discrepancias.
- **Detalle:** Decisión 3. Productos sin categoría y traducción: 0 discrepancias.
- **Detalle:** Decisión 4. Reseñas únicas por pedido: 0 discrepancias.
- **Detalle:** Decisión 5. Pagos agregados por pedido: 0 discrepancias.
- **Detalle:** Decisión 6. Normalización de clientes y vendedores: 0 discrepancias.
- **Detalle:** Decisión 7. Fechas inconsistentes: 0 discrepancias.
- **Detalle:** Decisiones encontradas en reportes/bitacora.md: ['1', '2', '3', '4', '5', '6', '7'] (esperadas 1 a 7).

## Observaciones sobre anomalías conocidas

- **Pedidos sin ítems en `items`:** 775 pedidos. Es una anomalía conocida del inventario; no se eliminó ni se considera incumplimiento de una regla.
- **Pedidos sin pagos:** 1 pedido. Es una anomalía conocida del inventario; no se eliminó ni se considera incumplimiento de una regla.
- **Productos originalmente sin categoría:** 610 productos; quedaron marcados como `sin_categoria` (610 en el esquema limpio), sin eliminarlos.
- **Categorías sin traducción:** 2 categorías y 13 productos (`pc_gamer` (3), `portateis_cozinha_e_preparadores_de_alimentos` (10)); conservan el nombre original en `categoria_ingles`.
- **Reseñas:** el esquema crudo tiene 99,224 filas y 547 pedidos con más de una reseña; el limpiador conservó una reseña por pedido y eliminó 551 filas según la decisión 4, dejando 98,673.
- **Pagos:** el esquema crudo tiene 103,886 filas; el limpiador las agregó por pedido y redujo 4,446 filas, dejando 99,440 filas en `limpio.pagos`.
- **Fechas inconsistentes:** 189 pedidos quedaron marcados con `fecha_inconsistente = verdadero` (despacho anterior a compra: 166; entrega anterior a despacho: 23); se conservaron los pedidos y no se consideran incumplimiento automático.
- **Ciudades normalizadas:** se modificaron 21 filas de vendedores (ciudades con separadores o espacios sobrantes) y 0 de clientes.

## Resultado general

- **Total de reglas evaluadas:** 15
- **Reglas aprobadas:** 15
- **Reglas fallidas:** 0
- **Reglas no comprobadas:** 0
- **Resultado general de la validación:** **APROBADA**
- **¿Se puede continuar con la etapa del modelador?:** **SÍ**
- **Indicación:** todas las reglas fueron comprobadas y aprobadas; se puede continuar con el modelador sobre el esquema limpio.

