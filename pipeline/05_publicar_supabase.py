# -*- coding: utf-8 -*-
"""Publica el esquema estrella de olist.duckdb en Supabase (PostgreSQL)."""
from datetime import datetime
from decimal import Decimal
import math
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import quote

import duckdb
import psycopg2
from psycopg2.extensions import parse_dsn
from psycopg2.extras import execute_values
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RAIZ = Path(__file__).resolve().parent.parent
ENV = RAIZ / ".env"
DB = RAIZ / "olist.duckdb"
REPORTES = RAIZ / "reportes"
REPORTE = REPORTES / "publicacion_supabase.md"
LOTE = 5000
PLACEHOLDER = "PEGUE_AQUI_SU_CADENA"

# Se aceptan los nombres en plural del modelo actual y los singulares indicados
# en el mensaje; se publica con el nombre real que exista en DuckDB.
GRUPOS_TABLAS = [
    {"referencia": "dim_cliente", "candidatos": ("dim_cliente", "dim_clientes"), "pk": "id_cliente"},
    {"referencia": "dim_producto", "candidatos": ("dim_producto", "dim_productos"), "pk": "id_producto"},
    {"referencia": "dim_vendedor", "candidatos": ("dim_vendedor", "dim_vendedores"), "pk": "id_vendedor"},
    {"referencia": "dim_fecha", "candidatos": ("dim_fecha",), "pk": "fecha"},
    {"referencia": "dim_pedido", "candidatos": ("dim_pedido",), "pk": "id_pedido"},
    {"referencia": "hechos_ventas", "candidatos": ("hechos_ventas",), "pk": None},
]
INDICES_HECHOS = ["fecha_compra", "id_pedido", "id_cliente", "id_producto", "id_vendedor"]


def qident(nombre):
    return '"' + str(nombre).replace('"', '""') + '"'


def sanitizar(texto, secretos):
    resultado = str(texto)
    for secreto in sorted((s for s in secretos if s), key=len, reverse=True):
        resultado = resultado.replace(secreto, "***")
    resultado = re.sub(r"(password\s*=\s*)(\S+)", r"\1***", resultado, flags=re.IGNORECASE)
    resultado = re.sub(r"(://[^:/@\s]+:)([^@\s]+)(@)", r"\1***\3", resultado)
    return resultado


def tipo_postgres(tipo_duckdb):
    tipo = str(tipo_duckdb).strip().upper()
    if tipo.startswith("DECIMAL") or tipo.startswith("NUMERIC"):
        m = re.match(r"(?:DECIMAL|NUMERIC)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", tipo)
        if m:
            return f"NUMERIC({m.group(1)},{m.group(2)})"
        return "NUMERIC"
    mapa = {
        "VARCHAR": "TEXT",
        "CHAR": "TEXT",
        "BPCHAR": "TEXT",
        "TEXT": "TEXT",
        "STRING": "TEXT",
        "INTEGER": "INTEGER",
        "INT": "INTEGER",
        "BIGINT": "BIGINT",
        "SMALLINT": "SMALLINT",
        "TINYINT": "SMALLINT",
        "BOOLEAN": "BOOLEAN",
        "BOOL": "BOOLEAN",
        "DATE": "DATE",
        "TIMESTAMP": "TIMESTAMP",
        "TIMESTAMP WITH TIME ZONE": "TIMESTAMPTZ",
        "DOUBLE": "DOUBLE PRECISION",
        "DOUBLE PRECISION": "DOUBLE PRECISION",
        "FLOAT": "DOUBLE PRECISION",
        "REAL": "REAL",
    }
    if tipo.startswith("TIMESTAMP"):
        return "TIMESTAMP"
    if tipo in mapa:
        return mapa[tipo]
    raise RuntimeError(f"Tipo de dato DuckDB sin equivalencia configurada: {tipo_duckdb!r}")


def limpiar_valor(valor):
    if valor is None:
        return None
    if type(valor).__name__ in ("NaTType", "NAType"):
        return None
    if isinstance(valor, float) and math.isnan(valor):
        return None
    try:
        if valor != valor:
            return None
    except Exception:
        pass
    return valor


def resolver_tablas(duck):
    existentes = {
        r[0]
        for r in duck.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'estrella' AND table_type = 'BASE TABLE'"
        ).fetchall()
    }
    resueltas = []
    for grupo in GRUPOS_TABLAS:
        encontradas = [c for c in grupo["candidatos"] if c in existentes]
        if not encontradas:
            raise RuntimeError(
                f"No existe en el esquema estrella la tabla esperada para "
                f"{grupo['referencia']} (candidatas: {', '.join(grupo['candidatos'])})."
            )
        if len(encontradas) > 1:
            raise RuntimeError(
                f"Existen varias tablas equivalentes en estrella para "
                f"{grupo['referencia']}: {', '.join(encontradas)}."
            )
        tabla = encontradas[0]
        columnas = duck.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = 'estrella' AND table_name = ? "
            "ORDER BY ordinal_position",
            [tabla],
        ).fetchall()
        if not columnas:
            raise RuntimeError(f"La tabla estrella.{tabla} no tiene columnas registradas.")
        info_columnas = [(c, tipo_postgres(t)) for c, t in columnas]
        if grupo["pk"] and grupo["pk"] not in [c for c, _ in info_columnas]:
            raise RuntimeError(
                f"La tabla estrella.{tabla} no contiene la columna de clave {grupo['pk']}."
            )
        resueltas.append(
            {
                "tabla": tabla,
                "columnas": info_columnas,
                "pk": grupo["pk"],
            }
        )
    return resueltas


def cargar_tabla(duck, pg, info):
    tabla = info["tabla"]
    columnas = info["columnas"]
    nombres = [c for c, _ in columnas]
    total = int(duck.execute(f"SELECT COUNT(*) FROM \"estrella\".{qident(tabla)}").fetchone()[0])
    print(f"\nTabla estrella.{tabla}: {total:,} filas en DuckDB", flush=True)

    cur = pg.cursor()
    cur.execute(f"DROP TABLE IF EXISTS \"estrella\".{qident(tabla)} CASCADE")
    definicion = ", ".join(f"{qident(c)} {t}" for c, t in columnas)
    cur.execute(f"CREATE TABLE \"estrella\".{qident(tabla)} ({definicion})")
    pg.commit()
    cur.close()

    lector = duck.cursor()
    cols_sql = ", ".join(qident(c) for c in nombres)
    lector.execute(f"SELECT {cols_sql} FROM \"estrella\".{qident(tabla)}")
    insert_sql = (
        f"INSERT INTO \"estrella\".{qident(tabla)} ({cols_sql}) VALUES %s"
    )
    insertadas = 0
    cur = pg.cursor()
    while True:
        lote = lector.fetchmany(LOTE)
        if not lote:
            break
        filas = [tuple(limpiar_valor(v) for v in fila) for fila in lote]
        execute_values(cur, insert_sql, filas, page_size=LOTE)
        pg.commit()
        insertadas += len(filas)
        porcentaje = (insertadas / total * 100.0) if total else 100.0
        print(
            f"  {tabla}: {insertadas:,}/{total:,} filas insertadas ({porcentaje:.1f}%)",
            flush=True,
        )
    cur.close()
    lector.close()
    return insertadas


def crear_llaves_e_indices(pg, tablas):
    cur = pg.cursor()
    claves = []
    for info in tablas:
        if not info["pk"]:
            continue
        tabla = info["tabla"]
        nombre = f"pk_{tabla}"
        cur.execute(
            f"ALTER TABLE \"estrella\".{qident(tabla)} "
            f"ADD CONSTRAINT {qident(nombre)} PRIMARY KEY ({qident(info['pk'])})"
        )
        claves.append((tabla, info["pk"], nombre))

    nombres_tablas = {i["tabla"] for i in tablas}
    if "hechos_ventas" not in nombres_tablas:
        raise RuntimeError("No se encontró hechos_ventas para crear sus índices.")
    indices = []
    for columna in INDICES_HECHOS:
        nombre = f"idx_hechos_ventas_{columna}"
        cur.execute(
            f"CREATE INDEX {qident(nombre)} ON \"estrella\".\"hechos_ventas\" "
            f"({qident(columna)})"
        )
        indices.append((nombre, columna))
    pg.commit()
    cur.close()
    return claves, indices


def verificar(duck, pg, tablas):
    cur = pg.cursor()
    comparacion = []
    for info in tablas:
        tabla = info["tabla"]
        n_duck = int(
            duck.execute(f"SELECT COUNT(*) FROM \"estrella\".{qident(tabla)}").fetchone()[0]
        )
        cur.execute(f"SELECT COUNT(*) FROM \"estrella\".{qident(tabla)}")
        n_pg = int(cur.fetchone()[0])
        comparacion.append((tabla, n_duck, n_pg, n_duck == n_pg))

    suma_duck = Decimal(
        duck.execute(
            "SELECT COALESCE(SUM(precio), 0) FROM \"estrella\".\"hechos_ventas\""
        ).fetchone()[0]
    ).quantize(Decimal("0.01"))
    cur.execute(
        "SELECT COALESCE(SUM(precio), 0) FROM \"estrella\".\"hechos_ventas\""
    )
    suma_pg = Decimal(cur.fetchone()[0]).quantize(Decimal("0.01"))
    cur.close()
    return comparacion, suma_duck, suma_pg, suma_duck == suma_pg


def escribir_reporte(fecha, duracion, comparacion, suma_duck, suma_pg,
                     suma_ok, claves, indices, tablas):
    ok_general = all(c[3] for c in comparacion) and suma_ok
    resultado = "APROBADA" if ok_general else "FALLIDA"
    lineas = [
        "# Publicación en Supabase",
        "",
        f"- **Fecha de publicación:** {fecha}",
        f"- **Duración total:** {duracion:.1f} segundos",
        "- **Origen:** esquema `estrella` de `olist.duckdb` (solo lectura)",
        "- **Destino:** esquema `estrella` de Supabase (PostgreSQL)",
        "- **Script:** `pipeline/05_publicar_supabase.py`",
        f"- **Resultado general:** **{resultado}**",
        "",
        "## Tabla comparativa",
        "",
        "| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |",
        "|---|---:|---:|---|",
    ]
    for tabla, n_duck, n_pg, coincide in comparacion:
        lineas.append(
            f"| `{tabla}` | {n_duck:,} | {n_pg:,} | {'SÍ' if coincide else 'NO'} |"
        )
    lineas.extend(
        [
            "",
            "## Suma de precio de `hechos_ventas`",
            "",
            "| Métrica | DuckDB | Supabase | Coincide |",
            "|---|---:|---:|---|",
            f"| Suma de `precio` | {suma_duck:,.2f} | {suma_pg:,.2f} | "
            f"{'SÍ' if suma_ok else 'NO'} |",
            "",
            "## Llaves e índices creados",
            "",
            "- **Claves primarias:** "
            + "; ".join(f"`{t}` (`{c}`)" for t, c, _ in claves)
            + ".",
            "- **Índices en `hechos_ventas`:** "
            + ", ".join(f"`{c}`" for _, c in indices)
            + ".",
            "",
            "## Notas",
            "",
            "- Las tablas se publicaron con los nombres reales del esquema `estrella` "
            "de `olist.duckdb` (en el modelo actual: "
            + ", ".join(f"`{i['tabla']}`" for i in tablas)
            + ").",
            "- La carga se realizó por lotes de 5.000 filas con `execute_values`; "
            "los valores NaN/NaT se convirtieron en NULL.",
            "- No se creó ningún objeto en el esquema `public`; todo quedó en el "
            "esquema `estrella`.",
            "- La cadena de conexión no se incluye en este informe.",
            "",
        ]
    )
    REPORTE.write_text("\n".join(lineas), encoding="utf-8")
    return reporte_ok(comparacion, suma_ok), ok_general


def reporte_ok(comparacion, suma_ok):
    return all(c[3] for c in comparacion) and suma_ok


def main():
    inicio = time.monotonic()
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not ENV.exists():
        print("ERROR: No existe el archivo .env del proyecto.")
        return 1
    load_dotenv(ENV, override=True)
    url = (os.getenv("DATABASE_URL") or "").strip()
    if not url:
        print("ERROR: La variable DATABASE_URL no existe en el archivo .env.")
        return 1
    if url == PLACEHOLDER:
        print(
            "ERROR: DATABASE_URL todavía contiene PEGUE_AQUI_SU_CADENA. "
            "Reemplace ese valor en el archivo .env antes de publicar."
        )
        return 1

    secretos = [url]
    try:
        params = parse_dsn(url)
    except Exception as exc:
        print("ERROR: DATABASE_URL no tiene un formato de conexión válido.")
        print("Mensaje de error exacto: " + sanitizar(str(exc).strip(), secretos))
        return 1
    if params.get("password"):
        password = str(params["password"])
        secretos.extend([password, quote(password, safe="")])
    params["sslmode"] = "require"

    if not DB.exists():
        print(f"ERROR: No existe la base DuckDB: {DB}")
        return 1

    duck = duckdb.connect(str(DB), read_only=True)
    pg = None
    try:
        try:
            tablas = resolver_tablas(duck)
        except Exception as exc:
            print("ERROR: " + sanitizar(str(exc), secretos))
            return 1

        try:
            pg = psycopg2.connect(**params)
        except Exception as exc:
            print("ERROR: No se pudo conectar a Supabase.")
            print("Mensaje de error exacto: " + sanitizar(str(exc).strip(), secretos))
            return 1

        try:
            cur = pg.cursor()
            cur.execute("CREATE SCHEMA IF NOT EXISTS \"estrella\"")
            pg.commit()
            cur.close()

            for info in tablas:
                cargar_tabla(duck, pg, info)

            claves, indices = crear_llaves_e_indices(pg, tablas)
            comparacion, suma_duck, suma_pg, suma_ok = verificar(duck, pg, tablas)
            duracion = time.monotonic() - inicio
            ok = reporte_ok(comparacion, suma_ok)
            escribir_reporte(
                fecha,
                duracion,
                comparacion,
                suma_duck,
                suma_pg,
                suma_ok,
                claves,
                indices,
                tablas,
            )
        except psycopg2.Error as exc:
            pg.rollback()
            print("ERROR de PostgreSQL/Supabase: " + sanitizar(str(exc).strip(), secretos))
            return 1
        except Exception as exc:
            print("ERROR durante la publicación: " + sanitizar(str(exc).strip(), secretos))
            return 1

        print("\nComparación final DuckDB vs Supabase:")
        print("| Tabla | Filas en DuckDB | Filas en Supabase | Coincide |")
        print("|---|---:|---:|---|")
        for tabla, n_duck, n_pg, coincide in comparacion:
            print(
                f"| `{tabla}` | {n_duck:,} | {n_pg:,} | "
                f"{'SÍ' if coincide else 'NO'} |"
            )
        print("")
        print(f"Suma de precio en hechos_ventas:")
        print(f"- DuckDB: {suma_duck:,.2f}")
        print(f"- Supabase: {suma_pg:,.2f}")
        print(f"- Coincide: {'SÍ' if suma_ok else 'NO'}")
        print("")
        print(f"Fecha de publicación: {fecha}")
        print(f"Duración: {duracion:.1f} segundos")
        print(f"Informe: {REPORTE}")
        print(f"Resultado general: {'APROBADO' if ok else 'FALLIDO'}")
        if not ok:
            print(
                "ERROR: Los datos publicados no coinciden con DuckDB. "
                "Revise el informe de publicación."
            )
            return 1
        return 0
    finally:
        if pg is not None:
            try:
                pg.close()
            except Exception:
                pass
        try:
            duck.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
