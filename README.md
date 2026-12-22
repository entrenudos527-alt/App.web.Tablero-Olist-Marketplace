# Tablero Olist · Marketplace

Aplicación web desarrollada con **Flask** y arquitectura **MVC** que responde 7 preguntas de negocio sobre el marketplace brasileño Olist. El tablero lee exclusivamente del esquema `estrella` de **Supabase (PostgreSQL)** y presenta indicadores, gráficos y una tabla de vendedores con filtros interactivos por año de compra y estado del cliente.

Proyecto académico de la **Universidad Fundepos · Técnico en IA Empresarial · Módulo 4**.

---

## Contenido

- [Qué responde el tablero](#qué-responde-el-tablero)
- [Características principales](#características-principales)
- [Arquitectura](#arquitectura)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Requisitos previos](#requisitos-previos)
- [Ejecución local](#ejecución-local)
- [Configuración de la base de datos](#configuración-de-la-base-de-datos)
- [Rutas y API](#rutas-y-api)
- [Definiciones de negocio](#definiciones-de-negocio)
- [Modelo de datos en Supabase](#modelo-de-datos-en-supabase)
- [Pipeline de datos local](#pipeline-de-datos-local)
- [Despliegue en Vercel desde GitHub](#despliegue-en-vercel-desde-github)
- [Seguridad](#seguridad)
- [Solución de problemas](#solución-de-problemas)

---

## Qué responde el tablero

1. ¿Cuánto vendemos y cómo evolucionan las ventas mes a mes?
2. ¿Qué categorías concentran las ventas? (Pareto)
3. ¿En qué estados de Brasil están nuestros clientes?
4. ¿Cómo pagan los clientes?
5. ¿Entregamos a tiempo?
6. ¿Qué tan satisfechos quedan los clientes y cuánto pesa una entrega tardía?
7. ¿Quiénes son los vendedores que más venden?

Todas las cifras, gráficos y lecturas responden a los filtros **Año de compra** y **Estado del cliente**, ambos con opción **Todos**.

---

## Características principales

- **6 indicadores:** ventas, pedidos, ticket promedio, clientes, calificación promedio y porcentaje de entregas tardías. El flete se muestra aparte dentro de la tarjeta de ventas.
- **7 visualizaciones:**
  - Línea de ventas mensuales.
  - Pareto de las 10 categorías con más ventas y porcentaje acumulado.
  - Barras de los 10 estados con más clientes, ordenadas por ventas.
  - Anillo de porcentaje de pedidos por tipo de pago principal.
  - Barras de días promedio de entrega por mes con línea de porcentaje de entregas tardías.
  - Distribución de calificaciones de 1 a 5 y comparación de calificación promedio entre entregas a tiempo y tardías.
  - Tabla con el top 10 de vendedores: posición, código, ciudad, estado, ventas y pedidos.
- **Lecturas dinámicas:** cada pregunta incluye una frase explicativa calculada con los datos recibidos de la API.
- **Formato es-CO:** punto para miles, coma para decimales e importes con prefijo `R$`.
- **Filtros sin recarga:** al cambiar año o estado se actualizan indicadores, gráficos, lecturas y tabla; el botón **Limpiar filtros** restaura los totales generales.
- **Estados de interfaz:** mensaje “Cargando datos...”, aviso superior ante errores de `/api/datos` y mensajes de “sin datos” cuando corresponde.
- **Diseño responsive:** dos columnas en escritorio y una sola columna en móvil (hasta 620 px), sin desbordes horizontales.
- **Sin agentes de IA embebidos:** la aplicación solo consulta datos ya publicados y no ejecuta el pipeline.

---

## Arquitectura

La aplicación sigue el patrón **MVC** dentro de la carpeta `tablero/`:

- **Modelos (`tablero/app/models/`):** conexión de solo lectura a Supabase y consultas SQL parametrizadas.
- **Controladores (`tablero/app/controllers/`):** rutas Flask para la vista HTML, la API JSON y el chequeo de salud.
- **Vistas (`tablero/app/views/templates/` y `tablero/app/static/`):** plantilla HTML, estilos CSS y JavaScript con Chart.js.
- **Fábrica de la aplicación (`tablero/app/__init__.py`):** `create_app()` configura Flask, plantillas, estáticos y blueprints.
- **Entrada local:** `tablero/iniciar_local.py`.
- **Entrada serverless para Vercel:** `tablero/api/index.py`, que importa `create_app` y expone `app = create_app()`.

Principios técnicos:

- Una conexión a Supabase por petición, con `sslmode=require`, cerrada siempre al terminar.
- Solo consultas `SELECT` parametrizadas; nunca se concatena texto del usuario en el SQL.
- Sin sentencias preparadas (`PREPARE`).
- El frontend consume exclusivamente `/api/filtros` y `/api/datos`; no consulta la base ni recalcula métricas de negocio.
- La carpeta `tablero/` es autocontenida para el despliegue en Vercel y no importa `duckdb` ni `pandas`.

---

## Estructura del repositorio

```text
Proyecto_Olist/
├── AGENTS.md
├── README.md
├── iniciar_tablero.bat
├── pyproject.toml
├── uv.lock
├── .gitignore
├── Insumos/                  # CSV originales (no se versionan)
├── pipeline/                 # Scripts del pipeline local de datos
│   ├── 01_perfilar.py
│   ├── 02_limpiar.py
│   ├── 03_validar.py
│   ├── 04_modelar.py
│   └── 05_publicar_supabase.py
├── reportes/                 # Informes del proyecto en Markdown
└── tablero/                  # Aplicación Flask lista para Vercel
    ├── api/
    │   └── index.py
    ├── app/
    │   ├── __init__.py
    │   ├── controllers/
    │   │   ├── __init__.py
    │   │   ├── api.py
    │   │   └── vistas.py
    │   ├── models/
    │   │   ├── __init__.py
    │   │   ├── consultas.py
    │   │   └── db.py
    │   ├── static/
    │   │   ├── css/estilos.css
    │   │   └── js/
    │   │       ├── graficos.js
    │   │       └── tablero.js
    │   └── views/templates/tablero.html
    ├── iniciar_local.py
    ├── requirements.txt
    └── vercel.json
```

Archivos que **no** se versionan por estar en `.gitignore`: `.env`, `.venv/`, `__pycache__/`, `olist.duckdb` e `Insumos/`.

---

## Requisitos previos

- **Python 3.12 o superior** (el proyecto usa `uv`).
- **uv** instalado y disponible en el PATH.
- Un proyecto de **Supabase** con el esquema `estrella` publicado.
- Para el despliegue: cuenta de **Vercel** y acceso al repositorio de GitHub.
- Para el pipeline local (opcional): los 8 CSV originales en `Insumos/`.

---

## Ejecución local

1. Instalar las dependencias del entorno del proyecto:

```powershell
uv sync
```

2. Crear un archivo `.env` en la raíz del proyecto con la cadena de conexión de Supabase (ver [Configuración de la base de datos](#configuración-de-la-base-de-datos)). El archivo `.env` no debe subirse a GitHub.

3. Iniciar el tablero. En Windows puedes ejecutar:

```powershell
.\iniciar_tablero.bat
```

El archivo `.bat` inicia `uv run tablero\iniciar_local.py` y abre el navegador en `http://localhost:5000` cuando el servidor está listo.

También puedes iniciarlo directamente:

```powershell
uv run tablero/iniciar_local.py
```

4. Abrir:

```text
http://localhost:5000
```

5. Comprobar la conexión a Supabase:

```text
http://localhost:5000/salud
```

Respuesta esperada:

```json
{
  "ok": true,
  "mensaje": "Conexión a Supabase operativa"
}
```

---

## Configuración de la base de datos

La aplicación lee la variable de entorno `DATABASE_URL` con `python-dotenv` en local y desde las variables de entorno del proyecto en Vercel.

Crea el archivo `.env` en la raíz (nunca lo subas al repositorio):

```env
DATABASE_URL=postgresql://usuario:contrasena@host:5432/postgres
```

La conexión fuerza automáticamente `sslmode=require` en `tablero/app/models/db.py`, por lo que no es necesario agregarlo en el código ni en el README con credenciales reales.

Consideraciones:

- La cadena debe corresponder a una base PostgreSQL de Supabase con el esquema `estrella`.
- El usuario debe tener permisos de lectura sobre las tablas del esquema `estrella`.
- Si `DATABASE_URL` no existe, está vacía o conserva el marcador de ejemplo, `/salud` responderá con error y la API devolverá un mensaje controlado sin exponer credenciales.
- En Vercel, `DATABASE_URL` se configura en **Project Settings → Environment Variables**, nunca en el código ni en `vercel.json`.

---

## Rutas y API

Todas las respuestas JSON usan `Content-Type: application/json; charset=utf-8`.

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Página principal del tablero. No consulta la base de datos. |
| `GET` | `/api/filtros` | Devuelve los años y estados disponibles para los selectores. |
| `GET` | `/api/datos` | Devuelve todos los indicadores, series y tablas del tablero. Acepta `anio` y `estado` opcionales. |
| `GET` | `/salud` | Comprueba la conexión a Supabase con una consulta mínima de lectura. |

### `GET /api/filtros`

Ejemplo de respuesta:

```json
{
  "anios": [2016, 2017, 2018],
  "estados": ["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"]
}
```

### `GET /api/datos`

Parámetros opcionales de consulta:

- `anio`: año de compra disponible (`2016`, `2017` o `2018`). Omitido, vacío o `Todos` significa sin filtro.
- `estado`: UF del estado del cliente (por ejemplo `SP`). Omitido, vacío o `Todos` significa sin filtro.

Ejemplos:

```text
GET /api/datos
GET /api/datos?anio=2018
GET /api/datos?anio=2018&estado=SP
```

Respuesta `200 OK`: objeto JSON con las siguientes llaves:

- `filtros_aplicados`: `{ "anio": ..., "estado": ... }`
- `indicadores`: ventas, flete, pedidos, ticket promedio, clientes, calificación promedio y porcentaje de entrega tardía.
- `ventas_por_mes`: serie mensual de ventas y flete.
- `categorias`: top 10 de categorías con ventas, porcentaje y porcentaje acumulado.
- `estados`: top 10 de estados con clientes, ventas y porcentaje de clientes.
- `pagos`: distribución de pedidos por tipo de pago principal.
- `entrega_por_mes`: días promedio de entrega, porcentaje tardío y pedidos con entrega por mes.
- `satisfaccion`: distribución de calificaciones de 1 a 5 y promedios comparativos.
- `vendedores`: top 10 de vendedores por ventas.

Errores:

- `400 Bad Request` si `anio` o `estado` tienen formato inválido o no existen en los filtros disponibles.
- `500 Internal Server Error` si falla la consulta a Supabase o ocurre un error interno; el mensaje no incluye credenciales.

### `GET /salud`

- `200 OK` cuando la conexión funciona.
- `503 Service Unavailable` cuando no se puede conectar a Supabase.

---

## Definiciones de negocio

| Concepto | Definición |
|---|---|
| **Ventas** | Suma de `precio` en `estrella.hechos_ventas`. |
| **Flete** | Suma de `flete` en `estrella.hechos_ventas`; se muestra aparte y no se suma a ventas. |
| **Pedidos** | Cantidad de `id_pedido` distintos en `hechos_ventas`. |
| **Ticket promedio** | Ventas dividido entre pedidos. |
| **Clientes** | Cantidad de `id_cliente_unico` distintos. |
| **Calificación promedio** | Promedio de `dim_pedido.calificacion` sobre pedidos distintos con calificación no nula. |
| **Porcentaje de entrega tardía** | Porcentaje de pedidos con `entrega_tardia = true` sobre pedidos con `dias_entrega` no nulo. |
| **Días de entrega** | Promedio de `dias_entrega` calculado solo sobre pedidos que tienen ese dato. |
| **Preguntas 4, 5 y 6** | Se calculan por pedido: primero se obtienen los `id_pedido` distintos filtrados de `hechos_ventas` y luego se unen con `dim_pedido`. Nunca se cuenta un pedido dos veces. |
| **Filtro de año** | Se aplica sobre `dim_fecha.anio` uniendo `hechos_ventas.fecha = dim_fecha.fecha`. |
| **Filtro de estado** | Se aplica sobre `dim_clientes.estado` (estado del cliente), no sobre el estado del pedido ni el del vendedor. |
| **Moneda** | Reales brasileños (`R$`), con formato es-CO: punto para miles y coma para decimales. |

---

## Modelo de datos en Supabase

El tablero consulta únicamente el esquema `estrella`:

| Tabla | Grano | Filas publicadas |
|---|---|---:|
| `estrella.hechos_ventas` | Un producto dentro de un pedido | 112.650 |
| `estrella.dim_pedido` | Un pedido | 99.441 |
| `estrella.dim_clientes` | Un cliente | 99.441 |
| `estrella.dim_productos` | Un producto | 32.951 |
| `estrella.dim_vendedores` | Un vendedor | 3.095 |
| `estrella.dim_fecha` | Un día del calendario | 774 |

La suma de `precio` de `hechos_ventas` coincide con la del modelo local: `R$ 13.591.643,70`.

---

## Pipeline de datos local

El tablero **no lee** `olist.duckdb` ni `Insumos/`. Esos archivos son solo insumos del pipeline local que construye y publica el modelo estrella.

Los scripts se ejecutan con `uv run` y están en `pipeline/`:

```powershell
uv run pipeline/01_perfilar.py
uv run pipeline/02_limpiar.py
uv run pipeline/03_validar.py
uv run pipeline/04_modelar.py
uv run pipeline/05_publicar_supabase.py
```

- `01_perfilar.py`: carga los CSV de `Insumos/` al esquema `crudo` de `olist.duckdb` y genera el inventario.
- `02_limpiar.py`: construye el esquema `limpio` con nombres en español y reglas de calidad.
- `03_validar.py`: valida reglas de negocio y genera el reporte de validación.
- `04_modelar.py`: construye el esquema `estrella` con tabla de hechos y dimensiones.
- `05_publicar_supabase.py`: publica el esquema `estrella` en Supabase usando `DATABASE_URL`.

Los informes y decisiones del proyecto están en `reportes/`.

---

## Despliegue en Vercel desde GitHub

El repositorio ya está preparado para desplegarse desde la carpeta `tablero/`.

### Archivos de despliegue incluidos

`tablero/requirements.txt`:

```text
flask==3.1.3
psycopg2-binary==2.9.13
python-dotenv==1.2.4
```

`tablero/vercel.json`:

```json
{
  "rewrites": [
    { "source": "/(.*)", "destination": "/api/index" }
  ]
}
```

`tablero/api/index.py` importa `create_app` desde `app` y expone `app = create_app()`.

### Pasos en Vercel

1. Entra a [vercel.com](https://vercel.com) e inicia sesión con tu cuenta de GitHub.
2. Selecciona **Add New → Project** e importa el repositorio:
   `App.web.Tablero-Olist-Marketplace`.
3. En la configuración del proyecto, cambia **Root Directory** a:

   ```text
   tablero
   ```

   Este paso es obligatorio porque `requirements.txt`, `vercel.json` y `api/index.py` viven dentro de `tablero/`.

4. Deja el **Framework Preset** como **Other** (o el detectado por Vercel para Python) y no agregues un Build Command personalizado.
5. En **Environment Variables**, agrega:

   | Variable | Valor |
   |---|---|
   | `DATABASE_URL` | Cadena de conexión PostgreSQL de Supabase (con permisos de lectura al esquema `estrella`) |

6. Haz clic en **Deploy**.
7. Cuando termine el despliegue, abre la URL pública asignada por Vercel y verifica:

   ```text
   https://TU-PROYECTO.vercel.app/
   https://TU-PROYECTO.vercel.app/salud
   https://TU-PROYECTO.vercel.app/api/filtros
   ```

Si `/salud` responde `{"ok": true, "mensaje": "Conexión a Supabase operativa"}`, la conexión desde Vercel está funcionando.

### Notas para Vercel

- No subas `.env` al repositorio; en Vercel la variable `DATABASE_URL` se configura en el panel del proyecto.
- `olist.duckdb` e `Insumos/` no se necesitan en Vercel y no están versionados.
- La carpeta `tablero/` no importa `duckdb` ni `pandas`; sus únicas dependencias de producción son las tres de `requirements.txt`.
- Cada petición abre y cierra su propia conexión a Supabase.

---

## Seguridad

- Solo se ejecutan consultas `SELECT` parametrizadas.
- La cadena de conexión se lee de variables de entorno; nunca se escribe en el código, reportes ni respuestas HTTP.
- Los errores de base de datos se devuelven con mensajes genéricos para no filtrar credenciales.
- `.env`, `.venv/`, `__pycache__/`, `olist.duckdb` e `Insumos/` están excluidos mediante `.gitignore`.
- No se deben incluir tokens, contraseñas ni cadenas de conexión en commits, capturas o documentación.

---

## Solución de problemas

| Problema | Causa probable | Solución |
|---|---|---|
| El navegador muestra `ERR_CONNECTION_REFUSED` en `localhost:5000` | El servidor local no está iniciado | Ejecuta `iniciar_tablero.bat` o `uv run tablero/iniciar_local.py`. |
| `/salud` responde `503` | `DATABASE_URL` ausente, inválida o Supabase no accesible | Revisa `.env` en local o la variable de entorno en Vercel; confirma que la base esté activa y permita conexiones SSL. |
| La página carga pero los indicadores muestran error | Falló `/api/datos` | Revisa `/salud` y los logs del servidor; el aviso superior muestra el mensaje controlado. |
| Vercel responde `404` o `500` | Root Directory incorrecto o variable faltante | Configura **Root Directory = `tablero`** y define `DATABASE_URL` en Environment Variables. |
| El filtro no devuelve datos | Combinación sin pedidos o parámetros fuera de `/api/filtros` | Usa los valores devueltos por `/api/filtros` o pulsa **Limpiar filtros**. |
| Puerto 5000 ocupado en local | Otro proceso está usando el puerto | Detén el proceso anterior o reinicia el equipo antes de lanzar el tablero. |
