# Arquitectura del tablero analítico Olist

- **Fecha:** 2026-12-19 14:06:02
- **Subagente:** arquitecto
- **Alcance:** diseño de la aplicación Flask (MVC) del tablero analítico dentro de `tablero/`.
- **Fuente de datos obligatoria:** esquema `estrella` de Supabase (PostgreSQL), mediante `DATABASE_URL` y `sslmode=require`. El tablero nunca lee `olist.duckdb` ni usa `duckdb` o `pandas`.
- **Estado de esta entrega:** documentación de arquitectura y estructura de carpetas/archivos vacíos. La lógica, las plantillas y los estilos los implementan los subagentes `backend` y `frontend`.

## 1. Objetivo y alcance

El tablero responde estas 7 preguntas de negocio sobre Olist:

1. ¿Cuánto vendemos y cómo evolucionan las ventas mes a mes?
2. ¿Qué categorías concentran las ventas? (Pareto)
3. ¿En qué estados de Brasil están nuestros clientes?
4. ¿Cómo pagan los clientes?
5. ¿Entregamos a tiempo?
6. ¿Qué tan satisfechos quedan los clientes y cuánto pesa una entrega tardía?
7. ¿Quiénes son los vendedores que más venden?

Todas las cifras y gráficos responden a dos filtros opcionales: **año de la compra** y **estado del cliente**. La aplicación no contiene agentes de IA ni ejecuta el pipeline; solo consulta datos ya publicados en Supabase.

## 2. Principios de arquitectura

- **MVC con Flask:** modelos en `tablero/app/models/`, controladores en `tablero/app/controllers/`, vistas en `tablero/app/views/templates/` y recursos visuales en `tablero/app/static/`.
- **Fuente única:** todas las consultas usan el esquema `estrella` de Supabase; no se lee `olist.duckdb` ni archivos de `Insumos/`.
- **Solo lectura:** únicamente sentencias `SELECT` con parámetros (`%s`). Nunca se concatena texto ingresado por el usuario en el SQL.
- **Sin sentencias preparadas:** no se usa `PREPARE` ni `prepare=True`; se usan parámetros de cliente de `psycopg2` con `cursor.execute(sql, params)`.
- **Una conexión por petición:** cada petición que consulta Supabase abre una sola conexión con `sslmode=require` y la cierra al terminar, incluso si hay error.
- **Secretos protegidos:** `DATABASE_URL` se lee de variables de entorno (Vercel) o del `.env` de la raíz del proyecto (local) con `python-dotenv`. Nunca se muestra, registra ni devuelve la cadena, la contraseña ni el detalle crudo de una conexión fallida.
- **Contrato JSON estable:** el frontend solo consume los datos definidos en este documento; no calcula métricas de negocio ni consulta la base directamente.
- **Tablero autocontenido:** todo lo necesario para Vercel vive dentro de `tablero/`.

## 3. Estructura de archivos y responsabilidades

Todos los archivos de la estructura se crearon **vacíos** en esta entrega; su contenido se implementa en las etapas siguientes.

```text
tablero/
├── api/
│   └── index.py
├── app/
│   ├── __init__.py
│   ├── controllers/
│   │   ├── __init__.py
│   │   ├── vistas.py
│   │   └── api.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── db.py
│   │   └── consultas.py
│   ├── static/
│   │   ├── css/
│   │   │   └── estilos.css
│   │   └── js/
│   │       ├── graficos.js
│   │       └── tablero.js
│   └── views/
│       └── templates/
│           └── tablero.html
├── iniciar_local.py
├── requirements.txt
└── vercel.json
```

| Archivo | Capa / tipo | Responsabilidad |
|---|---|---|
| `tablero/app/__init__.py` | Fábrica de la aplicación (composición) | Define `create_app()`: crea la app Flask, configura las carpetas de plantillas y estáticos, registra los controladores (blueprints) y manejadores de error. No ejecuta consultas ni se conecta a Supabase al importarse. |
| `tablero/app/models/db.py` | Modelo | Carga `DATABASE_URL` desde el entorno o desde `.env` (solo local), valida que exista y no sea el marcador `PEGUE_AQUI_SU_CADENA`, abre una conexión `psycopg2` con `sslmode=require`, la entrega mediante un gestor de contexto y la cierra siempre. Centraliza el saneamiento de errores para no filtrar credenciales. |
| `tablero/app/models/consultas.py` | Modelo | Contiene una función por pregunta de negocio y funciones para indicadores, filtros y salud. Recibe una conexión abierta, ejecuta únicamente `SELECT` parametrizados contra `estrella.*` y devuelve estructuras Python coherentes con el contrato JSON. No conoce Flask ni objetos HTTP. |
| `tablero/app/models/__init__.py` | Modelo (paquete) | Marca el paquete `app.models`; puede exponer las funciones públicas de `db.py` y `consultas.py`. Sin lógica propia. |
| `tablero/app/controllers/__init__.py` | Controlador (paquete) | Define la función de registro de blueprints/controladores que invoca `create_app()`. Sin consultas ni presentación. |
| `tablero/app/controllers/vistas.py` | Controlador | Atiende `GET /`: renderiza la plantilla `tablero.html`. No consulta la base; los datos llegan después por las rutas `/api/*` desde el JavaScript. |
| `tablero/app/controllers/api.py` | Controlador | Atiende `GET /api/filtros`, `GET /api/datos` y `GET /salud`. Valida los parámetros `anio` y `estado`, abre una conexión por petición, llama a las funciones de `consultas.py`, devuelve JSON con los códigos HTTP definidos y maneja errores sin exponer secretos. |
| `tablero/app/views/templates/tablero.html` | Vista | Página HTML del tablero: encabezado, filtros de año y estado, tarjetas de indicadores, secciones para las 7 preguntas, estados de carga/vacío/error y carga de CSS/JS. Usa Jinja para enlazar recursos estáticos; los datos se pintan con JavaScript. |
| `tablero/app/static/css/estilos.css` | Vista (recursos) | Estilos visuales del tablero: diseño claro y profesional, tarjetas, filtros, tablas, gráficos responsivos y legibilidad en escritorio. |
| `tablero/app/static/js/graficos.js` | Vista (recursos) | Funciones de dibujo de gráficos (barras, líneas, dona/torta, Pareto y distribución) a partir de los datos ya calculados del contrato JSON. Sin llamadas de red ni reglas de negocio. |
| `tablero/app/static/js/tablero.js` | Vista (recursos) | Lógica de interfaz: carga inicial, consulta `/api/filtros`, consulta `/api/datos` al cambiar filtros, formato de moneda (R$) y números (punto de miles, coma decimal), renderizado de indicadores, tablas y gráficos, y manejo de carga/error. No ejecuta SQL ni recalcula métricas de negocio. |
| `tablero/iniciar_local.py` | Entrada local | Importa `create_app()`, crea la aplicación y la ejecuta en `http://localhost:5000` con `app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)`. Se ejecuta con `uv run`; nunca usa `pip`. |
| `tablero/api/index.py` | Entrada Vercel | Punto de entrada de la función serverless: ajusta `sys.path` si es necesario, importa `create_app` desde `app` y expone la variable de módulo `app = create_app()`. No contiene lógica de negocio. |
| `tablero/vercel.json` | Configuración de despliegue | Configura el proyecto Vercel para dirigir todas las rutas HTTP a `/api/index.py` (la función Flask), de modo que `/`, `/api/*` y `/salud` funcionen en el mismo dominio. |
| `tablero/requirements.txt` | Dependencias de Vercel | Incluye solo `flask`, `psycopg2-binary` y `python-dotenv`. Nunca `duckdb`, `pandas` ni librerías del pipeline. |

**Nota:** no se crean archivos de lógica ni plantillas con contenido en esta entrega; todos los archivos listados existen con 0 bytes a la espera del `backend` y del `frontend`.

## 4. Flujo de una petición

1. El navegador solicita `GET /`.
2. `controllers/vistas.py` renderiza `templates/tablero.html` sin conectarse a Supabase.
3. `tablero.js` llama a `GET /api/filtros` para obtener los años y estados disponibles y llenar los selectores.
4. Al cargar y cada vez que cambia un filtro, `tablero.js` llama a `GET /api/datos` con los parámetros opcionales `anio` y `estado`.
5. `controllers/api.py` valida los parámetros, abre una conexión (`models/db.py`), llama a las funciones de `models/consultas.py` con esa misma conexión y cierra la conexión antes de responder.
6. El controlador devuelve un único JSON; `tablero.js` actualiza indicadores, tablas y gráficos usando `graficos.js`.
7. `GET /salud` permite comprobar la conexión a Supabase sin revelar credenciales.

## 5. Rutas de Flask

Todas las respuestas de la API usan `Content-Type: application/json; charset=utf-8`.

### 5.1 `GET /`

- **Controlador:** `controllers/vistas.py`.
- **Respuesta:** `200 OK`, HTML de `tablero.html`.
- **Base de datos:** no consulta Supabase.

### 5.2 `GET /api/filtros`

- **Controlador:** `controllers/api.py`.
- **Parámetros:** ninguno.
- **Controlador → modelo:** abre una conexión y consulta los valores disponibles.
- **Respuesta `200 OK`:**

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `anios` | `array<integer>` | Años de compra con ventas en `estrella.hechos_ventas`, orden ascendente. | `[2016, 2017, 2018]` |
| `estados` | `array<string>` | UFs de clientes con ventas, en mayúscula y orden alfabético. | `["AC", "AL", "AM", ..., "TO"]` |

Ejemplo:

```json
{
  "anios": [2016, 2017, 2018],
  "estados": ["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"]
}
```

- **Tablas/columnas:** `estrella.hechos_ventas` (`fecha`, `id_cliente`), `estrella.dim_fecha` (`fecha`, `anio`) y `estrella.dim_clientes` (`id_cliente`, `estado`).
- **Error de base de datos:** `503` con `{"error": "No se pudieron obtener los filtros."}`; nunca incluye la cadena de conexión.

### 5.3 `GET /api/datos`

- **Controlador:** `controllers/api.py`.
- **Parámetros de consulta opcionales:**
  - `anio`: entero (`2016`, `2017` o `2018` según `/api/filtros`). Omitido, vacío o `Todos` significa sin filtro de año.
  - `estado`: UF de dos letras mayúsculas (por ejemplo `SP`) según `/api/filtros`. Omitido, vacío o `Todos` significa sin filtro de estado del cliente.
- **Validación:** si `anio` no es un entero válido o no está en la lista de años disponibles, o si `estado` no está en la lista de estados disponibles, responde `400 Bad Request` con `{"error": "Parámetro anio inválido."}` o `{"error": "Parámetro estado inválido."}`. Los valores validados se pasan como parámetros SQL; nunca se concatenan.
- **Respuesta `200 OK`:** un único objeto JSON con las llaves de la sección 6.
- **Error de base de datos:** `503` con `{"error": "No se pudieron consultar los datos del tablero."}`. El detalle técnico saneado solo se registra en el servidor.
- **Conexión:** una sola conexión para toda la petición, compartida por todas las funciones de consulta y cerrada al finalizar.

### 5.4 `GET /salud`

- **Controlador:** `controllers/api.py`.
- **Comportamiento:** abre una conexión con `sslmode=require` y ejecuta una consulta mínima de lectura (`SELECT 1`). No consulta ni devuelve `DATABASE_URL`.
- **Éxito `200 OK`:**

```json
{
  "ok": true,
  "mensaje": "Conexión a Supabase operativa"
}
```

- **Fallo `503 Service Unavailable`:**

```json
{
  "ok": false,
  "mensaje": "No se pudo conectar a Supabase"
}
```

- **Reglas:** nunca devuelve la cadena de conexión, usuario, contraseña, host completo ni traza de la excepción. El error saneado se registra solo del lado servidor.

## 6. Contrato exacto del JSON de `GET /api/datos`

### 6.1 Convenciones

- El objeto raíz siempre contiene todas las llaves de primer nivel: `filtros_aplicados`, `indicadores`, `ventas_por_mes`, `categorias`, `estados`, `pagos`, `entrega_por_mes`, `satisfaccion` y `vendedores`.
- Los importes y porcentajes son **números JSON** (no cadenas), redondeados a 2 decimales. Los porcentajes van en escala `0.00` a `100.00`.
- Los conteos son enteros JSON.
- Cuando no hay datos para una métrica de promedio o porcentaje, el valor es `null`; los agregados básicos sin datos son `0` o `0.00`; los arreglos son `[]` (excepto `satisfaccion.distribucion`, que siempre tiene 5 elementos).
- Las fechas y periodos son cadenas; `periodo` usa el formato `"AAAA-MM"`.
- `filtros_aplicados` refleja los filtros efectivamente usados: `null` cuando el filtro no se aplicó.
- Los valores de `estado` son UFs en mayúscula; los de `tipo_pago` son los códigos originales de `dim_pedido.tipo_pago_principal` (por ejemplo `credit_card`, `boleto`, `voucher`, `debit_card`); las categorías usan la etiqueta `dim_productos.categoria_ingles`.

### 6.2 Diccionario de llaves, tipos y ejemplos

#### Raíz y filtros aplicados

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `filtros_aplicados` | `object` | Filtros usados en la respuesta. | `{"anio": 2017, "estado": "SP"}` |
| `filtros_aplicados.anio` | `integer \| null` | Año filtrado o `null` si es “Todos”. | `2017` |
| `filtros_aplicados.estado` | `string \| null` | UF del cliente filtrada o `null` si es “Todos”. | `"SP"` |

#### `indicadores`

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `indicadores.ventas` | `number` | Suma de `precio` de `hechos_ventas` con los filtros aplicados. | `432100.55` |
| `indicadores.flete` | `number` | Suma de `flete` de `hechos_ventas` con los filtros aplicados; se muestra aparte de ventas. | `51234.10` |
| `indicadores.pedidos` | `integer` | Cantidad de `id_pedido` distintos en `hechos_ventas` con los filtros aplicados. | `3210` |
| `indicadores.ticket_promedio` | `number` | `ventas / pedidos`, redondeado a 2 decimales; `0.00` si `pedidos = 0`. | `134.61` |
| `indicadores.clientes` | `integer` | Cantidad de `id_cliente_unico` distintos de los clientes de los pedidos filtrados. | `2980` |
| `indicadores.calificacion_promedio` | `number \| null` | Promedio de `calificacion` de los pedidos distintos filtrados con reseña; `null` si no hay ninguno. | `4.12` |
| `indicadores.porcentaje_entrega_tardia` | `number \| null` | Porcentaje de pedidos distintos filtrados con `dias_entrega` no nulo y `entrega_tardia = true`; `null` si no hay pedidos con `dias_entrega`. | `7.84` |

#### `ventas_por_mes` (arreglo de objetos, orden ascendente por año y mes)

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `ventas_por_mes[].anio` | `integer` | Año de compra. | `2017` |
| `ventas_por_mes[].mes` | `integer` | Mes de compra (1 a 12). | `1` |
| `ventas_por_mes[].periodo` | `string` | Periodo `"AAAA-MM"`. | `"2017-01"` |
| `ventas_por_mes[].ventas` | `number` | Suma de `precio` en el mes. | `32450.90` |
| `ventas_por_mes[].flete` | `number` | Suma de `flete` en el mes, mostrada aparte. | `3980.50` |

#### `categorias` (máximo 10 objetos, orden descendente por ventas)

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `categorias[].categoria` | `string` | `dim_productos.categoria_ingles` de la categoría. | `"bed_bath_table"` |
| `categorias[].ventas` | `number` | Suma de `precio` de los ítems de la categoría. | `50000.00` |
| `categorias[].porcentaje` | `number` | Porcentaje de las ventas de la categoría sobre el total de ventas filtradas. | `11.57` |
| `categorias[].porcentaje_acumulado` | `number` | Porcentaje acumulado de la categoría en el orden descendente de ventas de **todas** las categorías (Pareto), antes de recortar a las 10 primeras. | `21.29` |

#### `estados` (máximo 10 objetos, orden descendente por clientes)

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `estados[].estado` | `string` | UF del cliente (`dim_clientes.estado`). | `"SP"` |
| `estados[].clientes` | `integer` | Cantidad de `id_cliente_unico` distintos del estado. | `1234` |
| `estados[].ventas` | `number` | Suma de `precio` de los pedidos de clientes del estado. | `180000.00` |
| `estados[].porcentaje` | `number` | Porcentaje de clientes del estado sobre el total de clientes distintos filtrados. | `41.41` |

#### `pagos` (arreglo de objetos, orden descendente por pedidos)

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `pagos[].tipo_pago` | `string` | `dim_pedido.tipo_pago_principal` no nulo. | `"credit_card"` |
| `pagos[].pedidos` | `integer` | Cantidad de pedidos distintos filtrados con ese tipo de pago. | `2500` |
| `pagos[].porcentaje` | `number` | Porcentaje de pedidos del tipo sobre el total de pedidos distintos filtrados con `tipo_pago_principal` no nulo. | `77.88` |

#### `entrega_por_mes` (arreglo de objetos, orden ascendente por año y mes)

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `entrega_por_mes[].anio` | `integer` | Año de compra del pedido. | `2017` |
| `entrega_por_mes[].mes` | `integer` | Mes de compra del pedido (1 a 12). | `1` |
| `entrega_por_mes[].periodo` | `string` | Periodo `"AAAA-MM"`. | `"2017-01"` |
| `entrega_por_mes[].dias_promedio` | `number \| null` | Promedio de `dias_entrega` de los pedidos distintos del mes con `dias_entrega` no nulo. | `12.40` |
| `entrega_por_mes[].porcentaje_tardio` | `number \| null` | Porcentaje de pedidos distintos del mes con `dias_entrega` no nulo y `entrega_tardia = true`. | `6.25` |
| `entrega_por_mes[].pedidos_con_entrega` | `integer` | Cantidad de pedidos distintos del mes con `dias_entrega` no nulo. | `1200` |

#### `satisfaccion`

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `satisfaccion.distribucion` | `array<object>` | Siempre 5 objetos, con `calificacion` 1, 2, 3, 4 y 5 en orden ascendente. | ver abajo |
| `satisfaccion.distribucion[].calificacion` | `integer` | Calificación de la reseña (1 a 5). | `4` |
| `satisfaccion.distribucion[].pedidos` | `integer` | Pedidos distintos filtrados con esa calificación; 0 si no hay. | `600` |
| `satisfaccion.distribucion[].porcentaje` | `number` | Porcentaje de pedidos con esa calificación sobre el total de pedidos distintos filtrados con `calificacion` no nula; `0.00` si el total es 0. | `20.00` |
| `satisfaccion.promedio_a_tiempo` | `number \| null` | Promedio de `calificacion` de pedidos distintos filtrados con `calificacion` y `dias_entrega` no nulos y `entrega_tardia = false`. | `4.25` |
| `satisfaccion.promedio_tardio` | `number \| null` | Promedio de `calificacion` de pedidos distintos filtrados con `calificacion` y `dias_entrega` no nulos y `entrega_tardia = true`. | `2.80` |

#### `vendedores` (máximo 10 objetos, orden descendente por ventas)

| Llave | Tipo | Descripción | Ejemplo |
|---|---|---|---|
| `vendedores[].id_vendedor` | `string` | `dim_vendedores.id_vendedor`. | `"4a3ca9315b744ce9f8e9374361493884"` |
| `vendedores[].ciudad` | `string` | `dim_vendedores.ciudad`. | `"sao paulo"` |
| `vendedores[].estado` | `string` | UF del vendedor (`dim_vendedores.estado`). | `"SP"` |
| `vendedores[].ventas` | `number` | Suma de `precio` de los ítems del vendedor. | `18500.00` |
| `vendedores[].pedidos` | `integer` | Cantidad de `id_pedido` distintos del vendedor. | `120` |

### 6.3 Ejemplo completo de respuesta de `GET /api/datos`

Ejemplo abreviado (se muestran 2 elementos en arreglos que pueden tener hasta 10; la estructura y tipos de cada elemento son los definidos arriba):

```json
{
  "filtros_aplicados": {
    "anio": 2017,
    "estado": "SP"
  },
  "indicadores": {
    "ventas": 432100.55,
    "flete": 51234.10,
    "pedidos": 3210,
    "ticket_promedio": 134.61,
    "clientes": 2980,
    "calificacion_promedio": 4.12,
    "porcentaje_entrega_tardia": 7.84
  },
  "ventas_por_mes": [
    {
      "anio": 2017,
      "mes": 1,
      "periodo": "2017-01",
      "ventas": 32450.90,
      "flete": 3980.50
    },
    {
      "anio": 2017,
      "mes": 2,
      "periodo": "2017-02",
      "ventas": 35120.40,
      "flete": 4120.75
    }
  ],
  "categorias": [
    {
      "categoria": "bed_bath_table",
      "ventas": 50000.00,
      "porcentaje": 11.57,
      "porcentaje_acumulado": 11.57
    },
    {
      "categoria": "health_beauty",
      "ventas": 42000.00,
      "porcentaje": 9.72,
      "porcentaje_acumulado": 21.29
    }
  ],
  "estados": [
    {
      "estado": "SP",
      "clientes": 1234,
      "ventas": 180000.00,
      "porcentaje": 41.41
    },
    {
      "estado": "RJ",
      "clientes": 410,
      "ventas": 62000.00,
      "porcentaje": 13.76
    }
  ],
  "pagos": [
    {
      "tipo_pago": "credit_card",
      "pedidos": 2500,
      "porcentaje": 77.88
    },
    {
      "tipo_pago": "boleto",
      "pedidos": 500,
      "porcentaje": 15.58
    }
  ],
  "entrega_por_mes": [
    {
      "anio": 2017,
      "mes": 1,
      "periodo": "2017-01",
      "dias_promedio": 12.40,
      "porcentaje_tardio": 6.25,
      "pedidos_con_entrega": 1200
    },
    {
      "anio": 2017,
      "mes": 2,
      "periodo": "2017-02",
      "dias_promedio": 11.80,
      "porcentaje_tardio": 5.40,
      "pedidos_con_entrega": 1310
    }
  ],
  "satisfaccion": {
    "distribucion": [
      { "calificacion": 1, "pedidos": 60, "porcentaje": 2.00 },
      { "calificacion": 2, "pedidos": 45, "porcentaje": 1.50 },
      { "calificacion": 3, "pedidos": 195, "porcentaje": 6.50 },
      { "calificacion": 4, "pedidos": 600, "porcentaje": 20.00 },
      { "calificacion": 5, "pedidos": 2100, "porcentaje": 70.00 }
    ],
    "promedio_a_tiempo": 4.25,
    "promedio_tardio": 2.80
  },
  "vendedores": [
    {
      "id_vendedor": "4a3ca9315b744ce9f8e9374361493884",
      "ciudad": "sao paulo",
      "estado": "SP",
      "ventas": 18500.00,
      "pedidos": 120
    },
    {
      "id_vendedor": "1f50f9207a9a4b0c9d7e2b6a8c3d4e5f",
      "ciudad": "curitiba",
      "estado": "PR",
      "ventas": 17200.00,
      "pedidos": 98
    }
  ]
}
```

### 6.4 Casos sin datos

- Si los filtros no devuelven pedidos: `ventas = 0.00`, `flete = 0.00`, `pedidos = 0`, `ticket_promedio = 0.00`, `clientes = 0`, `calificacion_promedio = null` y `porcentaje_entrega_tardia = null`.
- Arreglos `ventas_por_mes`, `categorias`, `estados`, `pagos`, `entrega_por_mes` y `vendedores`: `[]`.
- `satisfaccion.distribucion`: 5 objetos con `pedidos = 0` y `porcentaje = 0.00`; `promedio_a_tiempo = null` y `promedio_tardio = null`.
- En un mes sin pedidos con `dias_entrega`, no aparece en `entrega_por_mes`; si un promedio o porcentaje de un grupo no tiene denominador, se devuelve `null`.

## 7. Definiciones de negocio y trazabilidad tabla/columnas

### 7.1 Filtros y conjunto base de pedidos

- **Filtro `anio`:** se aplica sobre `estrella.dim_fecha.anio` uniendo `hechos_ventas.fecha = dim_fecha.fecha`. No se usa el año extraído de `fecha_compra` en el código para mantener una sola fuente calendario.
- **Filtro `estado`:** se aplica sobre `estrella.dim_clientes.estado` uniendo `hechos_ventas.id_cliente = dim_clientes.id_cliente`. Es el estado del **cliente**, no el estado del pedido (`hechos_ventas.estado` / `dim_pedido.estado`) ni el estado del vendedor (`dim_vendedores.estado`).
- **Pedidos filtrados (para preguntas 4, 5 y 6):** primero se obtiene la lista de `hechos_ventas.id_pedido` distintos que cumplen los filtros (uniendo `dim_fecha` y `dim_clientes` según corresponda). Luego se une esa lista con `estrella.dim_pedido` por `id_pedido`. Así cada pedido se cuenta una sola vez aunque tenga varios ítems. Nunca se une `dim_pedido` directamente a los ítems de `hechos_ventas` sin deduplicar.
- **Ventas:** `SUM(hechos_ventas.precio)` sobre las filas de ítems filtradas.
- **Flete:** `SUM(hechos_ventas.flete)` sobre las filas de ítems filtradas; se muestra aparte y no se suma a ventas.
- **Pedidos:** `COUNT(DISTINCT hechos_ventas.id_pedido)` sobre las filas filtradas.
- **Ticket promedio:** `ventas / pedidos`; `0.00` si `pedidos = 0`.
- **Clientes:** `COUNT(DISTINCT dim_clientes.id_cliente_unico)` de los clientes asociados a los pedidos filtrados. `id_cliente_unico` no es clave única de `dim_clientes`, por eso se usa `COUNT(DISTINCT)`.
- **Entrega tardía y días de entrega:** solo se consideran pedidos distintos filtrados con `dim_pedido.dias_entrega IS NOT NULL`. Los pedidos con `dias_entrega` nulo se excluyen del numerador y del denominador de entrega tardía, días promedio y comparación de satisfacción por entrega.

### 7.2 Tabla y columnas usadas por cada pregunta

| Pregunta / salida | Tablas del esquema `estrella` | Columnas usadas y uso |
|---|---|---|
| **Indicadores generales** (`indicadores`) | `hechos_ventas`, `dim_clientes`, `dim_pedido` | `hechos_ventas`: `precio`, `flete`, `id_pedido`, `id_cliente`, `fecha`; `dim_clientes`: `id_cliente`, `id_cliente_unico`, `estado`; `dim_pedido`: `id_pedido`, `calificacion`, `dias_entrega`, `entrega_tardia`. Ventas, flete, pedidos y ticket salen de los hechos; clientes de `dim_clientes`; calificación y entrega tardía de `dim_pedido` usando pedidos distintos. |
| **1. ¿Cuánto vendemos y cómo evolucionan las ventas mes a mes?** (`ventas_por_mes`) | `hechos_ventas`, `dim_fecha`, `dim_clientes` | `hechos_ventas`: `precio`, `flete`, `id_pedido`, `fecha`, `id_cliente`; `dim_fecha`: `fecha`, `anio`, `mes` (agrupación mensual y filtro de año); `dim_clientes`: `id_cliente`, `estado` (filtro de estado). Se agrupa por `dim_fecha.anio` y `dim_fecha.mes`. |
| **2. ¿Qué categorías concentran las ventas? (Pareto)** (`categorias`) | `hechos_ventas`, `dim_productos`, `dim_fecha`, `dim_clientes` | `hechos_ventas`: `precio`, `id_producto`, `fecha`, `id_cliente`; `dim_productos`: `id_producto`, `categoria_ingles`; `dim_fecha`: `fecha`, `anio`; `dim_clientes`: `id_cliente`, `estado`. Se agrupa por `dim_productos.categoria_ingles`, se ordena por ventas descendentes y se calcula el acumulado sobre todas las categorías antes de limitar a 10. |
| **3. ¿En qué estados de Brasil están nuestros clientes?** (`estados`) | `hechos_ventas`, `dim_clientes`, `dim_fecha` | `hechos_ventas`: `precio`, `id_cliente`, `fecha`; `dim_clientes`: `id_cliente`, `id_cliente_unico`, `estado`; `dim_fecha`: `fecha`, `anio`. Se agrupa por `dim_clientes.estado`; `clientes` es `COUNT(DISTINCT id_cliente_unico)`; `ventas` es la suma de precios de los ítems de esos clientes; se muestran los 10 estados con más clientes. |
| **4. ¿Cómo pagan los clientes?** (`pagos`) | `hechos_ventas`, `dim_pedido`, `dim_fecha`, `dim_clientes` | Primero `hechos_ventas`: `id_pedido`, `fecha`, `id_cliente` (para filtrar y deduplicar pedidos); luego `dim_pedido`: `id_pedido`, `tipo_pago_principal`. Se excluyen pedidos con `tipo_pago_principal` nulo y se agrupa por tipo. No se usan `total_pagado` ni `n_pagos` para porcentajes de pedidos. |
| **5. ¿Entregamos a tiempo?** (`entrega_por_mes`, `indicadores.porcentaje_entrega_tardia`) | `hechos_ventas`, `dim_pedido`, `dim_fecha`, `dim_clientes` | Pedidos distintos de `hechos_ventas` (`id_pedido`, `fecha`, `id_cliente`) unidos a `dim_pedido`: `id_pedido`, `dias_entrega`, `entrega_tardia`; `dim_fecha`: `fecha`, `anio`, `mes`; `dim_clientes`: `id_cliente`, `estado`. Se filtra `dias_entrega IS NOT NULL`; `dias_promedio = AVG(dias_entrega)`; `porcentaje_tardio = 100 * SUM(entrega_tardia) / COUNT(*)` de pedidos válidos; `pedidos_con_entrega` es el conteo de esos pedidos. |
| **6. ¿Qué tan satisfechos quedan los clientes y cuánto pesa una entrega tardía?** (`satisfaccion`, `indicadores.calificacion_promedio`) | `hechos_ventas`, `dim_pedido`, `dim_fecha`, `dim_clientes` | Pedidos distintos de `hechos_ventas` (`id_pedido`, `fecha`, `id_cliente`) unidos a `dim_pedido`: `id_pedido`, `calificacion`, `dias_entrega`, `entrega_tardia`; `dim_fecha` y `dim_clientes` para filtros. Distribución de 1 a 5 con `calificacion` no nula; promedios comparativos solo con `dias_entrega` no nulo y `calificacion` no nula, separados por `entrega_tardia` verdadero/falso. `calificacion_promedio` usa todos los pedidos filtrados con calificación no nula. |
| **7. ¿Quiénes son los vendedores que más venden?** (`vendedores`) | `hechos_ventas`, `dim_vendedores`, `dim_fecha`, `dim_clientes` | `hechos_ventas`: `precio`, `id_pedido`, `id_vendedor`, `fecha`, `id_cliente`; `dim_vendedores`: `id_vendedor`, `ciudad`, `estado`; `dim_fecha`: `fecha`, `anio`; `dim_clientes`: `id_cliente`, `estado`. Se agrupa por `id_vendedor`, `ciudad`, `estado`; `ventas = SUM(precio)`; `pedidos = COUNT(DISTINCT id_pedido)`; top 10 por ventas descendentes. |
| **Filtros disponibles** (`/api/filtros`) | `hechos_ventas`, `dim_fecha`, `dim_clientes` | `hechos_ventas.fecha` con `dim_fecha.fecha`/`anio` para los años con ventas; `hechos_ventas.id_cliente` con `dim_clientes.id_cliente`/`estado` para las UFs con ventas. |

### 7.3 Reglas de orden y desempate

- `ventas_por_mes`: ascendente por `anio`, luego `mes`.
- `categorias`: descendente por `ventas`; desempate por `categoria` ascendente. El acumulado se calcula con todas las categorías antes de limitar a 10.
- `estados`: descendente por `clientes`, luego `ventas`; desempate por `estado` ascendente; máximo 10.
- `pagos`: descendente por `pedidos`; desempate por `tipo_pago` ascendente.
- `entrega_por_mes`: ascendente por `anio`, luego `mes`.
- `satisfaccion.distribucion`: `calificacion` 1 a 5 ascendente, siempre 5 filas.
- `vendedores`: descendente por `ventas`, luego `pedidos`; desempate por `id_vendedor` ascendente; máximo 10.

### 7.4 Columnas que no se usan para evitar doble conteo

- `dim_pedido.total_pagado`, `dim_pedido.n_pagos` y `dim_pedido.calificacion` están en grano pedido. Si se unieran a `hechos_ventas` sin deduplicar, se repetirían por cada ítem. El diseño usa la lista de pedidos distintos para las preguntas 4, 5 y 6 y solo necesita `tipo_pago_principal`, `calificacion`, `dias_entrega` y `entrega_tardia` de `dim_pedido`.
- `hechos_ventas.estado` y `dim_pedido.estado` no se usan para el filtro `estado` del tablero, porque ese filtro se refiere al estado del cliente (`dim_clientes.estado`).

## 8. Conexión a Supabase, seguridad y manejo de errores

### 8.1 `app/models/db.py`

- En local, carga `.env` de la raíz del proyecto (`Proyecto_Olist/.env`) con `python-dotenv`; en Vercel, `DATABASE_URL` se configura como variable de entorno del proyecto. `load_dotenv` no debe sobrescribir una variable ya definida en el entorno.
- Si `DATABASE_URL` no existe, está vacía o contiene `PEGUE_AQUI_SU_CADENA`, se produce un error controlado de configuración sin mostrar el valor.
- Al construir la conexión se fuerza `sslmode=require` (también si la URL no lo incluye). Se abre con `psycopg2`, se entrega una conexión por petición y se cierra en un bloque `finally`/gestor de contexto.
- No se usa un pool global ni conexiones persistentes entre peticiones.
- Los mensajes de error que se devuelven al cliente son genéricos (`No se pudo conectar a Supabase`, `No se pudieron consultar los datos del tablero`). Cualquier detalle técnico que se registre se sanea para eliminar la cadena completa, la contraseña y parámetros sensibles.

### 8.2 `app/models/consultas.py`

- Todas las funciones reciben una conexión ya abierta (y, cuando corresponda, los filtros validados) y solo ejecutan `SELECT` sobre `estrella.hechos_ventas`, `estrella.dim_clientes`, `estrella.dim_productos`, `estrella.dim_vendedores`, `estrella.dim_fecha` y `estrella.dim_pedido`.
- Los filtros se pasan como parámetros (`%s`); nunca se interpola texto del usuario con `f-strings`, `format`, `+` ni concatenación.
- No se ejecutan `INSERT`, `UPDATE`, `DELETE`, `DDL`, `PREPARE` ni `EXECUTE`; `psycopg2` usa parámetros de cliente (sin sentencias preparadas del servidor).
- Las funciones devuelven `int`, `float`, `str` y `None` listos para `jsonify`, redondeando importes y porcentajes a 2 decimales. Se evita devolver `Decimal`, `NaN` o infinitos.
- Funciones previstas (una por bloque del contrato): `obtener_filtros`, `obtener_indicadores`, `obtener_ventas_por_mes`, `obtener_categorias`, `obtener_estados`, `obtener_pagos`, `obtener_entrega_por_mes`, `obtener_satisfaccion`, `obtener_vendedores` y `verificar_salud`. El controlador las orquesta dentro de una única conexión por petición.

### 8.3 Validación de parámetros y errores HTTP

| Situación | Código | Cuerpo JSON |
|---|---:|---|
| `anio` o `estado` inválido en `/api/datos` | `400` | `{"error": "Parámetro anio inválido."}` o `{"error": "Parámetro estado inválido."}` |
| Supabase no disponible o error de configuración en `/api/datos` | `503` | `{"error": "No se pudieron consultar los datos del tablero."}` |
| Filtros no disponibles por error de conexión en `/api/filtros` | `503` | `{"error": "No se pudieron obtener los filtros."}` |
| Falla de conexión en `/salud` | `503` | `{"ok": false, "mensaje": "No se pudo conectar a Supabase"}` |
| Error inesperado no controlado | `500` | `{"error": "Error interno del tablero."}` |

En ningún caso la respuesta incluye `DATABASE_URL`, contraseña, usuario, traza de pila ni sentencia SQL con datos del usuario.

## 9. Ejecución local y despliegue en Vercel

### 9.1 Local

1. Las dependencias del proyecto se administran con `uv` (`uv add`); el `.env` de la raíz contiene `DATABASE_URL` con la cadena de Supabase.
2. Desde la raíz del proyecto se ejecuta:

   ```text
   uv run tablero/iniciar_local.py
   ```

3. `iniciar_local.py` importa `create_app` desde `app`, crea `app = create_app()` y levanta el servidor en `http://localhost:5000` (sin recarga automática para evitar dobles conexiones).
4. El tablero lee Supabase en cada petición que lo requiere; no abre ni lee `olist.duckdb`.
5. No se usa `pip` en ningún caso.

### 9.2 Vercel

- **Directorio raíz del proyecto en Vercel:** `tablero/`. Todo lo necesario queda dentro de esa carpeta.
- **Función serverless:** `tablero/api/index.py` agrega la carpeta `tablero/` al `sys.path` si es necesario, importa `create_app` desde `app` y expone la variable de módulo `app = create_app()`. Vercel la detecta como aplicación WSGI.
- **Rutas:** `tablero/vercel.json` redirige todas las rutas (`/`, `/api/filtros`, `/api/datos`, `/salud` y los estáticos de Flask) hacia `/api/index.py`, por lo que las rutas de Flask funcionan igual que en local.
- **Dependencias:** Vercel instala solo lo indicado en `tablero/requirements.txt`: `flask`, `psycopg2-binary` y `python-dotenv`. No hay `duckdb`, `pandas`, `olist.duckdb` ni `Insumos/` en el despliegue.
- **Variables de entorno:** `DATABASE_URL` se configura en la configuración del proyecto de Vercel; nunca se sube `.env` ni se escribe la cadena en el repositorio. El código usa `sslmode=require`.
- **Base de datos:** Supabase, esquema `estrella`; no se necesita ningún archivo local para que el tablero funcione en Vercel.

## 10. Criterios de aceptación para las etapas siguientes

### Backend

- `create_app()` se puede importar sin conectarse a Supabase y registra las rutas `/`, `/api/filtros`, `/api/datos` y `/salud`.
- Cada ruta de API abre como máximo una conexión por petición, con `sslmode=require`, y la cierra al terminar (incluidos los errores).
- `/api/datos` devuelve exactamente las llaves, tipos y reglas de la sección 6, tanto con filtros como sin ellos, y responde `400` ante parámetros inválidos.
- Ninguna consulta concatena texto del usuario, ninguna usa `PREPARE` y todas son `SELECT` sobre `estrella.*`.
- `/salud` responde `200` cuando Supabase responde y `503` cuando falla, sin filtrar la cadena de conexión.
- `iniciar_local.py` levanta el tablero con `uv run` en `http://localhost:5000`.
- `api/index.py` importa `create_app` y expone `app` para Vercel.
- `requirements.txt` contiene solo `flask`, `psycopg2-binary` y `python-dotenv`.

### Frontend

- `tablero.html` incluye los filtros de año y estado, los indicadores y las 7 visualizaciones/preguntas.
- `tablero.js` consume exclusivamente `/api/filtros`, `/api/datos` y `/salud`; no consulta la base ni recalcula ventas, pedidos, ticket o porcentajes de negocio.
- Todos los indicadores y gráficos se actualizan al cambiar `anio` o `estado`, muestran los filtros aplicados y presentan estados de carga, vacío y error.
- Los importes se muestran en reales brasileños (`R$`) con punto para miles y coma para decimales; los porcentajes y promedios respetan la misma convención.
- `graficos.js` dibuja los gráficos a partir de los datos del contrato, sin lógica de negocio.
