# Plan de trabajo del proyecto Olist

Objetivo: convertir los 8 CSV de `Insumos/` en un modelo estrella confiable en `olist.duckdb` y construir una aplicación web local Flask (MVC) para operar el pipeline con botones.

Orden oficial de subagentes:

1. perfilador
2. limpiador
3. validador
4. modelador
5. arquitecto
6. backend
7. frontend

El planificador no escribe código ni modifica datos; solo organiza y verifica el cumplimiento de este plan.

---

## 1. perfilador

**Estado de la Entrega 1: TERMINADA — 2026-12-16.**

Cifras principales: 8 tablas cargadas en el esquema `crudo` de `olist.duckdb` (`pedidos` 99,441 filas; `items` 112,650; `pagos` 103,886; `resenas` 99,224; `clientes` 99,441; `productos` 32,951; `vendedores` 3,095; `traduccion` 71). Hallazgos: 610 productos sin categoría; 789 `review_id` repetidos (814 filas adicionales) y 547 pedidos con más de una reseña; 775 pedidos sin ítems; 1 pedido sin pago; 2 categorías sin traducción (13 productos); 0 pedidos con entrega anterior a la compra y 61 con entrega anterior a la aprobación; 96,096 `customer_unique_id` únicos frente a 99,441 `customer_id` únicos. Informe: `reportes/inventario.md`. Script: `pipeline/01_perfilar.py`.

**Siguiente subagente: limpiador.**

- **Qué recibe:** los 8 archivos CSV de `Insumos/`, las reglas de `AGENTS.md` y la autorización del usuario.
- **Tareas en orden:**
  1. Crear la base `olist.duckdb` y el esquema `crudo`.
  2. Cargar cada CSV tal como llega, en una tabla por archivo y con todas las columnas como texto.
  3. Hacer el inventario de calidad exacto de cada tabla: número de filas y columnas, nulos/vacíos, duplicados, cardinalidades, formatos, valores inválidos y anomalías.
  4. Escribir `reportes/inventario.md` con cifras exactas, sin corregir nada.
- **Qué entrega:** esquema `crudo` cargado en `olist.duckdb` y `reportes/inventario.md`.
- **Cómo se comprueba que terminó:**
  - Existen las 8 tablas en el esquema `crudo`.
  - Las filas coinciden con los CSV: clientes 99,441; pedidos 99,441; ítems 112,650; pagos 103,886; reseñas 104,719; productos 32,951; vendedores 3,095; traducción 71.
  - Todas las columnas son texto y el inventario reporta cifras exactas.
  - El script `pipeline/01_perfilar.py` se ejecuta con `uv run` sin errores.

---

## 2. limpiador

**Estado de la Entrega 2: TERMINADA — 2026-12-16.**

Cifras principales: esquema `limpio` creado leyendo solo de `crudo`, con `pedidos` 99,441 filas; `items` 112,650; `pagos` 99,440; `resenas` 98,673; `productos` 32,951; `clientes` 99,441; `vendedores` 3,095. Decisiones aplicadas: nombres en español en todas las tablas; conversión de fechas a TIMESTAMP y precios/fletes/pagos a DECIMAL(12,2), calificación y número de ítem a entero; 610 productos sin categoría marcados como `sin_categoria` y `categoria_ingles` agregada en 32,951 productos (32,328 traducidos y 623 conservan el original); reseñas deduplicadas por pedido (551 filas menos); pagos agregados por pedido (4,446 filas menos); normalización de ciudades/estados (21 ciudades de vendedores cambiadas y 0 de clientes) y `id_cliente_unico` conservado; 189 pedidos marcados con `fecha_inconsistente` (166 despacho anterior a compra y 23 entrega anterior a despacho). No se eliminaron filas de `pedidos` ni de `items`. Informe: `reportes/bitacora.md`. Script: `pipeline/02_limpiar.py`.

**Siguiente subagente: validador.**

- **Qué recibe:** el esquema `crudo` de `olist.duckdb`, `reportes/inventario.md` y las decisiones de limpieza que indique el usuario.
- **Tareas en orden:**
  1. Leer el inventario y las decisiones aprobadas por el usuario.
  2. Crear el esquema `limpio` aplicando únicamente esas decisiones, sin tocar el esquema `crudo`.
  3. Nombrar tablas y columnas en español, en minúscula y sin tildes.
  4. Registrar cada decisión en `reportes/bitacora.md` con tabla, columna, qué se hizo, por qué y cuántas filas afectó.
  5. Reportar y preguntar al usuario cualquier problema adicional no previsto.
- **Qué entrega:** esquema `limpio` en `olist.duckdb` y `reportes/bitacora.md`.
- **Cómo se comprueba que terminó:**
  - El esquema `crudo` permanece sin cambios.
  - Todas las tablas y columnas del esquema `limpio` cumplen la nomenclatura en español, minúscula y sin tildes.
  - Cada cambio tiene su entrada en la bitácora con el número de filas afectadas.
  - No se borraron filas sin dejar constancia en `reportes/bitacora.md`.
  - El script `pipeline/02_limpiar.py` se ejecuta con `uv run` sin errores y es reejecutable.

---

## 3. validador

- **Qué recibe:** el esquema `limpio` (y, cuando exista, el esquema `estrella`) de `olist.duckdb` y las reglas de negocio que indique el usuario.
- **Tareas en orden:**
  1. Aplicar cada regla de negocio indicada por el usuario sobre la capa correspondiente.
  2. Determinar para cada regla si termina en APROBADA o FALLIDA, con la cifra exacta que lo demuestra.
  3. Si una regla falla, explicar cuántas filas la incumplen y mostrar 5 ejemplos.
  4. Escribir `reportes/reporte_validacion.md` sin modificar ninguna tabla.
- **Qué entrega:** `reportes/reporte_validacion.md` actualizado (y el script `pipeline/03_validar.py` operativo).
- **Cómo se comprueba que terminó:**
  - Cada regla tiene veredicto APROBADA o FALLIDA y la cifra que lo respalda.
  - Toda regla fallida incluye cantidad de filas incumplidas y 5 ejemplos.
  - Ninguna tabla fue modificada por el validador.
  - El script `pipeline/03_validar.py` se ejecuta con `uv run` sin errores.
- **Nota de dependencia:** esta validación inicial sobre `limpio` actúa como compuerta previa para habilitar "4. Modelar"; tras el modelador puede volver a ejecutarse para validar también `estrella`.

---

## 4. modelador

**Estado de la Entrega 4: TERMINADA — 2026-12-16.**

Cifras principales: esquema `estrella` creado leyendo solo de `limpio` con `dim_cliente` 99,441 filas; `dim_producto` 32,951; `dim_vendedor` 3,095; `dim_fecha` 774 días (2016-09-04 a 2018-10-17); `dim_pedido` 99,441; `hechos_ventas` 112,650. `hechos_ventas` coincide con `limpio.items` en filas (112,650) y suma de `precio` (13,591,643.70); 0 filas con `total != precio + flete`; 0 filas huérfanas sin cliente, producto, vendedor, fecha o pedido; 0 claves duplicadas en las dimensiones. Script: `pipeline/04_modelar.py`.

**Siguiente subagente: arquitecto.** (La revalidación del esquema `estrella` con el validador es opcional y posterior, si el usuario la solicita.)

- **Qué recibe:** únicamente el esquema `limpio` de `olist.duckdb` y `AGENTS.md`.
- **Tareas en orden:**
  1. Leer exclusivamente el esquema `limpio`.
  2. Construir el esquema `estrella` con la tabla de hechos `hechos_ventas` y sus dimensiones.
  3. Garantizar el grano de `hechos_ventas`: un producto dentro de un pedido; ninguna unión debe aumentar el número de filas.
  4. Al terminar, comparar el número de filas y la suma de precio contra el esquema `limpio`.
  5. Dejar operable el script `pipeline/04_modelar.py` (reejecutable, con `CREATE OR REPLACE`).
- **Qué entrega:** esquema `estrella` en `olist.duckdb` y el script `pipeline/04_modelar.py`.
- **Cómo se comprueba que terminó:**
  - Existen `hechos_ventas` y sus dimensiones en el esquema `estrella`.
  - El número de filas de `hechos_ventas` coincide con los ítems de pedido de la capa `limpio` (no aumentó por uniones).
  - La suma de precio coincide exactamente con la del esquema `limpio`.
  - Las tablas y columnas usan nombres en español, minúscula y sin tildes.
  - El script se ejecuta con `uv run` sin errores.

---

## 5. arquitecto

- **Qué recibe:** `AGENTS.md` (sección "Aplicación del pipeline"), el plan de trabajo y el estado actual del proyecto.
- **Tareas en orden:**
  1. Diseñar la arquitectura MVC de la aplicación Flask dentro de `app/`.
  2. Definir cada archivo y su responsabilidad.
  3. Definir cada ruta Flask, los datos que entrega a la vista y el contrato backend-frontend.
  4. Crear las carpetas vacías de la aplicación: `app/models`, `app/controllers`, `app/views/templates`, `app/static`.
  5. Escribir `reportes/arquitectura.md`.
- **Qué entrega:** `reportes/arquitectura.md` y las carpetas vacías de `app/`.
- **Cómo se comprueba que terminó:**
  - `reportes/arquitectura.md` describe archivos, responsabilidades, rutas Flask y datos entregados a las vistas.
  - La arquitectura respeta lo descrito en `AGENTS.md` (MVC, estructura de `app/`, pantalla principal y reglas de la aplicación).
  - Las carpetas existen vacías.
  - No se escribió lógica ni plantillas HTML.

---

## 6. backend

- **Qué recibe:** `reportes/arquitectura.md`, las reglas de la aplicación de `AGENTS.md` y los scripts de `pipeline/`.
- **Tareas en orden:**
  1. Programar `app/models`, `app/controllers` y `app/main.py` siguiendo `reportes/arquitectura.md`.
  2. Implementar las rutas definidas: ejecución de cada etapa y del pipeline completo como proceso aparte con el mismo Python del proyecto, estados/horas/duraciones, habilitación de "4. Modelar" según `reportes/reporte_validacion.md`, panel de estado de la base de datos y pestañas de informes.
  3. Consultar `olist.duckdb` en modo solo lectura y cerrar la conexión después de cada consulta.
  4. Instalar Flask con `uv add` (nunca `pip`) y dejar operativo `iniciar_app.bat` con `uv run` y apertura del navegador, según el contrato de la arquitectura.
  5. Probar cada ruta y mostrar los resultados.
- **Qué entrega:** `app/models`, `app/controllers`, `app/main.py` (y los archivos de arranque/configuración que defina la arquitectura).
- **Cómo se comprueba que terminó:**
  - Se probó cada ruta y se mostró el resultado.
  - Los scripts de `pipeline/` y las plantillas HTML no fueron modificados.
  - Cada ejecución de etapa ocurre en un proceso aparte con el Python del proyecto.
  - Las conexiones a DuckDB son de solo lectura y se cierran tras cada consulta.
  - "4. Modelar" queda deshabilitado si no existe `reportes/reporte_validacion.md` o si contiene FALLIDA.
  - Flask está instalado con `uv add` y la app arranca con `uv run` mediante `iniciar_app.bat`.

---

## 7. frontend

- **Qué recibe:** `reportes/arquitectura.md` y el contrato de rutas/datos definido por el arquitecto.
- **Tareas en orden:**
  1. Construir las plantillas en `app/views/templates` y los estilos en `app/static`.
  2. Implementar la pantalla principal: 4 botones en orden, botón de pipeline completo, estados con hora y duración, condición visual de "4. Modelar", panel "Estado de la base de datos" con filas por esquema y cifras grandes, y las 3 pestañas de informes.
  3. Mostrar todos los estados sin leer código: sin ejecutar, correcto y con error, con colores y textos claros.
  4. Aplicar diseño claro y sobrio, en español, que se vea bien en un portátil.
- **Qué entrega:** plantillas HTML y archivos estáticos (CSS) en `app/views/templates` y `app/static`.
- **Cómo se comprueba que terminó:**
  - Todas las páginas/vistas de la arquitectura existen y usan solo los datos que entregan las rutas definidas.
  - No se modificaron modelos ni controladores.
  - Los tres estados (sin ejecutar, correcto, con error) se distinguen claramente por color y texto.
  - La interfaz está en español y es legible en tamaño portátil.

---

## Orden de trabajo y dependencias

```text
Datos:
  Insumos/ (8 CSV)
       |
       v
  [1] perfilador  -->  [2] limpiador  -->  [3] validador  -->  [4] modelador
                                             |                      |
                                             | (reporte_validacion) | (capa estrella)
                                             |                      |
                                             |                      +--> revalidación opcional
                                             v
                                      habilita botón "4. Modelar"

Aplicación:
  AGENTS.md
       |
       v
  [5] arquitecto  -->  [6] backend  --+
       |                 |             |
       | (contrato MVC)  |             +--> integración / pruebas de rutas
       |                 |             |
       +---------->  [7] frontend  ----+
                          ^
                          |
               usa solo el contrato de rutas

Dependencias clave:
- [2] depende de [1]; [3] inicial depende de [2]; [4] depende de [3] aprobada y [2].
- [6] depende de [5] y de los scripts de pipeline ([1]-[4]) para ejecutarlos;
  también de [3] para la regla de habilitación de "4. Modelar".
- [7] depende de [5]; puede avanzar en paralelo con [6] usando el contrato de la arquitectura,
  pero la verificación visual final requiere [6] funcionando.
- [4] y [5] pertenecen a cadenas distintas, por lo que el arquitecto puede iniciarse
  una vez definido el plan, sin esperar a que termine el modelador.
```

---

## Publicación en Supabase

**Estado de la Entrega: TERMINADA — 2026-12-19 12:50:24.**

- **Script:** `pipeline/05_publicar_supabase.py`
- **Destino:** esquema `estrella` de Supabase (PostgreSQL), sin crear objetos en `public`.
- **Duración:** 55.4 segundos.
- **Resultado general:** APROBADA.

Cifras comparadas entre `olist.duckdb` (solo lectura) y Supabase:

| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |
|---|---:|---:|---|
| `dim_clientes` | 99,441 | 99,441 | SÍ |
| `dim_productos` | 32,951 | 32,951 | SÍ |
| `dim_vendedores` | 3,095 | 3,095 | SÍ |
| `dim_fecha` | 774 | 774 | SÍ |
| `dim_pedido` | 99,441 | 99,441 | SÍ |
| `hechos_ventas` | 112,650 | 112,650 | SÍ |

- **Suma de `precio` en `hechos_ventas`:** 13,591,643.70 en DuckDB y 13,591,643.70 en Supabase; coincide SÍ.
- **Carga:** por lotes de 5.000 filas con `execute_values`; valores NaN/NaT convertidos en NULL.
- **Llaves primarias creadas:** `dim_clientes` (`id_cliente`), `dim_productos` (`id_producto`), `dim_vendedores` (`id_vendedor`), `dim_fecha` (`fecha`) y `dim_pedido` (`id_pedido`).
- **Índices creados en `hechos_ventas`:** `fecha_compra`, `id_pedido`, `id_cliente`, `id_producto` e `id_vendedor`.
- **Informe:** `reportes/publicacion_supabase.md`.

---

## Arquitectura del tablero

**Estado de la Entrega: TERMINADA — 2026-12-19 14:06:02.**

- **Documento:** `reportes/arquitectura_tablero.md`.
- **Alcance:** arquitectura MVC del tablero analítico Olist en Flask, con lectura exclusiva del esquema `estrella` de Supabase mediante `DATABASE_URL` y `sslmode=require`; sin `olist.duckdb`, `duckdb` ni `pandas`.
- **Rutas definidas:** `GET /`, `GET /api/filtros`, `GET /api/datos` (parámetros opcionales `anio` y `estado`) y `GET /salud`.
- **Contrato definido:** indicadores (`ventas`, `flete`, `pedidos`, `ticket_promedio`, `clientes`, `calificacion_promedio`, `porcentaje_entrega_tardia`), `ventas_por_mes`, `categorias` (top 10 con porcentaje acumulado Pareto), `estados` (top 10), `pagos`, `entrega_por_mes`, `satisfaccion` y `vendedores` (top 10), con tablas y columnas de `estrella` trazadas por pregunta.
- **Estructura creada en `tablero/`:** carpetas `api`, `app/controllers`, `app/models`, `app/static/css`, `app/static/js`, `app/views/templates` y 15 archivos vacíos: `api/index.py`, `app/__init__.py`, `app/controllers/__init__.py`, `app/controllers/vistas.py`, `app/controllers/api.py`, `app/models/__init__.py`, `app/models/db.py`, `app/models/consultas.py`, `app/static/css/estilos.css`, `app/static/js/graficos.js`, `app/static/js/tablero.js`, `app/views/templates/tablero.html`, `iniciar_local.py`, `requirements.txt` y `vercel.json`.
- **Ejecución definida:** local con `uv run tablero/iniciar_local.py` en `http://localhost:5000`; Vercel con `tablero/api/index.py` importando `create_app` y exponiendo `app`, más `vercel.json` dirigiendo las rutas a la función.
- **Dependencias para Vercel:** solo `flask`, `psycopg2-binary` y `python-dotenv`.
- **Sin lógica ni plantillas escritas:** los archivos quedaron vacíos para las etapas siguientes.

**Siguiente subagente: backend.**

---

## Backend del tablero

**Estado de la Entrega: TERMINADA — 2026-12-19 14:12:28.**

- **Archivos implementados:** `tablero/app/models/db.py`, `tablero/app/models/consultas.py`, `tablero/app/models/__init__.py`, `tablero/app/controllers/__init__.py`, `tablero/app/controllers/vistas.py`, `tablero/app/controllers/api.py`, `tablero/app/__init__.py`, `tablero/api/index.py`, `tablero/iniciar_local.py`, `tablero/requirements.txt` y `tablero/vercel.json`.
- **Rutas operativas:** `GET /`, `GET /api/filtros`, `GET /api/datos` (parámetros opcionales `anio` y `estado`) y `GET /salud`.
- **Conexión:** una por petición a Supabase mediante `DATABASE_URL`, `sslmode=require`, solo consultas `SELECT` parametrizadas al esquema `estrella`, sin sentencias preparadas y cerrada siempre al terminar.
- **Reglas de negocio:** ventas = suma de `precio` con flete aparte; pedidos y clientes distintos; preguntas 4, 5 y 6 calculadas sobre la lista de pedidos distintos filtrados antes de unir `dim_pedido`; entrega tardía y días de entrega solo sobre pedidos con `dias_entrega` no nulo.
- **Seguridad:** errores de base de datos responden JSON en español con código 500 en `/api/datos` y `/api/filtros` (503 en `/salud`) sin mostrar la cadena de conexión; parámetros inválidos responden 400.
- **Pruebas con `uv run`:**
  - `GET /salud`: `200`, `{"ok": true, "mensaje": "Conexión a Supabase operativa"}`.
  - `GET /api/filtros`: `200`, años `[2016, 2017, 2018]` y 27 estados.
  - `GET /api/datos` sin filtros: ventas `13,591,643.70`; pedidos `98,666`; ticket promedio `137.75`; clientes `95,420`; mes de mayor venta `2017-11` con `1,010,271.37`; primera categoría `health_beauty` con `1,258,681.34`; primer estado `SP` con `39,981` clientes y `5,202,955.05` en ventas; tarjeta de crédito `75.49%` de los pedidos pagados (`74,479` pedidos); calificación promedio `4.10`; entregas tardías `8.11%` (`7,827` de `96,476` pedidos con entrega); días promedio de entrega `12.50`.
  - `GET /api/datos?anio=2018`: `200`, ventas `7,386,050.80`, pedidos `53,775`, ticket promedio `137.35`.
- **Validaciones:** `anio=2019`, `anio=abc` y `estado=ZZ` responden `400`; `GET /` responde `200`; `api/index.py` e `iniciar_local.py` crean la app Flask con las rutas registradas.
- **Integridad:** no se modificaron los scripts de `pipeline/` ni se escribieron las páginas HTML, CSS o JS.

**Siguiente subagente: frontend.**

---

## Frontend del tablero

**Estado de la Entrega: TERMINADA — 2026-12-19 14:26:57.**

- **Archivos implementados:** `tablero/app/views/templates/tablero.html`, `tablero/app/static/css/estilos.css`, `tablero/app/static/js/graficos.js` y `tablero/app/static/js/tablero.js`.
- **Estructura de la página:** encabezado con título, subtítulo y fuente de datos; barra con filtros de año de compra y estado del cliente (opción “Todos”), botón “Limpiar filtros”, indicador “Cargando datos...” y resumen de filtros aplicados; seis indicadores (Ventas, Pedidos, Ticket promedio, Clientes, Calificación promedio y Entregas tardías); siete tarjetas con las preguntas completas; pie con la leyenda institucional y la fecha de la consulta.
- **Gráficos con Chart.js (CDN):** pregunta 1 línea de ventas mensuales a todo el ancho; pregunta 2 barras horizontales de las 10 categorías con línea de porcentaje acumulado (Pareto); pregunta 3 barras de los 10 estados con más ventas; pregunta 4 anillo de porcentaje de pedidos por tipo de pago; pregunta 5 barras de días promedio de entrega por mes con línea de porcentaje de entregas tardías; pregunta 6 barras de distribución de calificaciones 1 a 5 y cifras de calificación promedio con entrega a tiempo y con entrega tardía; pregunta 7 tabla del top 10 de vendedores (posición, código de 8 caracteres, ciudad, estado, ventas y pedidos).
- **Lecturas dinámicas:** cada pregunta muestra una frase calculada con los datos recibidos; los tipos de pago se presentan en español (Tarjeta de crédito, Boleto bancario, Bono y Tarjeta débito).
- **Formato y diseño:** números en formato es-CO con punto de miles y coma decimal; importes con prefijo `R$`; paleta azul marino `#22304C`, terracota `#B4552F`, verde `#2E7D5B` y gris `#5C6B85` sobre fondo `#F6F7F9`; tipografía del sistema; indicadores a 28 px en negrita; sin degradados, sombras fuertes ni emojis; rejilla de dos columnas en portátil y una columna en móvil.
- **Consumo de datos:** exclusivamente `GET /api/filtros` y `GET /api/datos`; al cambiar un filtro o pulsar “Limpiar filtros” se actualizan indicadores, gráficos, lecturas y tabla sin recargar la página; se cancela la petición anterior si hay cambios seguidos. Ante error de `/api/datos` se muestra un aviso claro en la parte superior y se conservan los datos visibles.
- **Pruebas con `uv run` y navegador:**
  - Carga inicial sin filtros: ventas `R$ 13.591.643,70`, pedidos `98.666`, ticket `R$ 137,75`, clientes `95.420`, calificación `4,10`, entregas tardías `8,11 %`; conversión de pago principal `Tarjeta de crédito · 75,49 %`, `Boleto bancario · 19,88 %`, `Bono · 3,09 %`, `Tarjeta débito · 1,54 %`; fecha de consulta `19 de diciembre de 2026`.
  - Cambio a `anio=2018`: ventas `R$ 7.386.050,80`, pedidos `53.775`, ticket `R$ 137,35`, sin recarga de página y con “Cargando datos...” visible durante la consulta.
  - Filtro combinado `anio=2018` y `estado=SP`: ventas `R$ 2.975.757,23`, pedidos `23.741`, ticket `R$ 125,34`, y restauración de los totales con “Limpiar filtros”.
  - Error simulado `500` de `/api/datos`: aviso visible con el mensaje en español, datos previos conservados y recuperación posterior.
  - Consola del navegador sin errores; capturas revisadas en escritorio (seis indicadores en fila y dos columnas de preguntas) y emulación móvil real de 390 px (una columna, sin desborde horizontal de la página y tabla con desplazamiento interno).
- **Integridad:** no se modificaron los modelos ni los controladores del backend ni los scripts de `pipeline/`; `tablero` quedó disponible en `http://localhost:5000` con `uv run tablero/iniciar_local.py`.
