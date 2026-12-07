"""Copia el historial local a Azure SQL sin alterar los identificadores existentes."""

from dataclasses import dataclass
from contextlib import closing
from os import getenv
from pathlib import Path
import sqlite3

from dotenv import load_dotenv


class ErrorAzureSql(OSError):
    pass


def mensaje_error_conexion(error: Exception) -> str:
    """Traduce códigos conocidos sin mostrar la cadena ni la contraseña."""
    actual = error
    vistos = set()
    while actual is not None and id(actual) not in vistos:
        vistos.add(id(actual))
        codigo = getattr(actual, "native_error", None)
        if codigo == 40615:
            return "Azure SQL bloquea la IP de este equipo (40615). Agrégala en Redes del servidor."
        if codigo == 18456:
            return "Azure SQL rechazó el usuario o la contraseña (18456)."
        if codigo == 40613:
            return "La base Azure SQL aún no está disponible (40613). Espera a que termine la implementación."
        actual = actual.__cause__ or actual.__context__
    return "No se pudo conectar a Azure SQL. Revisa servidor, IP permitida y credenciales."


@dataclass(frozen=True)
class ResumenSincronizacion:
    recolecciones: int
    opiniones: int
    vinculos: int
    analisis: int
    comparaciones: int


TABLAS = (
    ("recolecciones", "id, plataforma, url, tipo, titulo, autor, fecha", "id"),
    ("opiniones", "id, huella, identificador_externo, texto, fecha_publicacion, recomienda", "id"),
    ("recoleccion_opiniones", "recoleccion_id, posicion, opinion_id", "recoleccion_id, posicion"),
    ("analisis", "id, recoleccion_id, fecha, resultados", "id"),
    ("comparaciones_locales", "id, analisis_id, fecha, modelo, resultados", "id"),
)

ESQUEMA = (
    """IF OBJECT_ID(N'dbo.app_recolecciones', N'U') IS NULL
       CREATE TABLE dbo.app_recolecciones (
           id BIGINT NOT NULL PRIMARY KEY, plataforma NVARCHAR(40) NOT NULL,
           url NVARCHAR(2048) NOT NULL, tipo NVARCHAR(40) NOT NULL,
           titulo NVARCHAR(MAX) NOT NULL, autor NVARCHAR(MAX) NULL,
           fecha NVARCHAR(64) NOT NULL)""",
    """IF OBJECT_ID(N'dbo.app_opiniones', N'U') IS NULL
       CREATE TABLE dbo.app_opiniones (
           id BIGINT NOT NULL PRIMARY KEY, huella NVARCHAR(64) NOT NULL UNIQUE,
           identificador_externo NVARCHAR(512) NULL, texto NVARCHAR(MAX) NOT NULL,
           fecha_publicacion NVARCHAR(64) NULL, recomienda BIT NULL)""",
    """IF OBJECT_ID(N'dbo.app_recoleccion_opiniones', N'U') IS NULL
       CREATE TABLE dbo.app_recoleccion_opiniones (
           recoleccion_id BIGINT NOT NULL, posicion INT NOT NULL,
           opinion_id BIGINT NOT NULL,
           CONSTRAINT PK_app_recoleccion_opiniones PRIMARY KEY (recoleccion_id, posicion),
           CONSTRAINT FK_app_ro_recoleccion FOREIGN KEY (recoleccion_id)
               REFERENCES dbo.app_recolecciones(id),
           CONSTRAINT FK_app_ro_opinion FOREIGN KEY (opinion_id)
               REFERENCES dbo.app_opiniones(id))""",
    """IF OBJECT_ID(N'dbo.app_analisis', N'U') IS NULL
       CREATE TABLE dbo.app_analisis (
           id BIGINT NOT NULL PRIMARY KEY, recoleccion_id BIGINT NOT NULL,
           fecha NVARCHAR(64) NOT NULL, resultados NVARCHAR(MAX) NOT NULL,
           CONSTRAINT FK_app_analisis_recoleccion FOREIGN KEY (recoleccion_id)
               REFERENCES dbo.app_recolecciones(id))""",
    """IF OBJECT_ID(N'dbo.app_comparaciones_locales', N'U') IS NULL
       CREATE TABLE dbo.app_comparaciones_locales (
           id BIGINT NOT NULL PRIMARY KEY, analisis_id BIGINT NOT NULL,
           fecha NVARCHAR(64) NOT NULL, modelo NVARCHAR(256) NOT NULL,
           resultados NVARCHAR(MAX) NOT NULL,
           CONSTRAINT FK_app_comparacion_analisis FOREIGN KEY (analisis_id)
               REFERENCES dbo.app_analisis(id))""",
)


def obtener_cadena_conexion() -> str:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    cadena = (getenv("AZURE_SQL_CONNECTIONSTRING") or "").strip()
    if not cadena:
        raise ErrorAzureSql("Configura AZURE_SQL_CONNECTIONSTRING en .env para conectar Azure SQL.")
    return cadena


def comprobar_conexion(*, cadena_conexion: str | None = None, conectar=None) -> str:
    """Comprueba la base seleccionada sin crear tablas ni escribir datos."""
    cadena = cadena_conexion or obtener_cadena_conexion()
    if conectar is None:
        try:
            from mssql_python import connect as conectar
        except ImportError as error:
            raise ErrorAzureSql("Instala mssql-python en .venv para conectar Azure SQL.") from error
    try:
        conexion = conectar(cadena)
        try:
            cursor = conexion.cursor()
            try:
                cursor.execute("SELECT DB_NAME()")
                fila = cursor.fetchone()
                if not fila or not fila[0]:
                    raise ErrorAzureSql("Azure SQL no devolvió el nombre de la base.")
                return str(fila[0])
            finally:
                cursor.close()
        finally:
            conexion.close()
    except ErrorAzureSql:
        raise
    except Exception as error:
        raise ErrorAzureSql(mensaje_error_conexion(error)) from error


def sincronizar_historial(
    ruta_sqlite: Path, *, cadena_conexion: str | None = None, conectar=None,
) -> ResumenSincronizacion:
    """Inserta filas ausentes. Una segunda ejecución no duplica registros."""
    ruta_sqlite = Path(ruta_sqlite).resolve()
    if not ruta_sqlite.is_file():
        raise ErrorAzureSql("No se encontró el historial SQLite para sincronizar.")
    cadena = cadena_conexion or obtener_cadena_conexion()
    if conectar is None:
        try:
            from mssql_python import connect as conectar
        except ImportError as error:
            raise ErrorAzureSql("Instala mssql-python en .venv para conectar Azure SQL.") from error

    try:
        conexion = conectar(cadena)
    except Exception as error:
        raise ErrorAzureSql(mensaje_error_conexion(error)) from error

    try:
        with closing(sqlite3.connect(ruta_sqlite.as_uri() + "?mode=ro", uri=True)) as origen:
            origen.row_factory = sqlite3.Row
            cursor = conexion.cursor()
            try:
                for sentencia in ESQUEMA:
                    cursor.execute(sentencia)
                cantidades = []
                for tabla, columnas, clave in TABLAS:
                    nombres = [nombre.strip() for nombre in columnas.split(",")]
                    nombres_clave = clave.split(", ")
                    cursor.execute(f"SELECT {clave} FROM dbo.app_{tabla}")
                    existentes = {tuple(fila) for fila in cursor.fetchall()}
                    condiciones = " AND ".join(f"destino.{nombre} = ?" for nombre in nombres_clave)
                    marcadores = ", ".join("?" for _ in nombres)
                    sentencia = (
                        f"INSERT INTO dbo.app_{tabla} ({columnas}) "
                        f"SELECT {marcadores} WHERE NOT EXISTS "
                        f"(SELECT 1 FROM dbo.app_{tabla} AS destino WHERE {condiciones})"
                    )
                    filas = origen.execute(f"SELECT {columnas} FROM {tabla} ORDER BY rowid")
                    cantidad = 0
                    for fila in filas:
                        claves = tuple(fila[nombre] for nombre in nombres_clave)
                        if claves not in existentes:
                            cursor.execute(sentencia, tuple(fila) + claves)
                            existentes.add(claves)
                        cantidad += 1
                    cantidades.append(cantidad)
                conexion.commit()
                return ResumenSincronizacion(*cantidades)
            except Exception:
                conexion.rollback()
                raise
            finally:
                cursor.close()
    except sqlite3.Error as error:
        raise ErrorAzureSql("No se pudo leer el historial SQLite local.") from error
    except ErrorAzureSql:
        raise
    except Exception as error:
        raise ErrorAzureSql("No se pudo sincronizar Azure SQL. Comprueba permisos y espacio de la base.") from error
    finally:
        conexion.close()
