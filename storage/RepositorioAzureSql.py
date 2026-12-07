"""Historial de recolecciones y análisis consultado directamente en Azure SQL."""

from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from json import dumps, loads
from pathlib import Path

from domain.Modelos import (
    AnalisisGuardado, Aspecto, ComparacionGuardada, Fuente, Opinion,
    Plataforma, ResultadoComparacion, ResultadoRecoleccion,
    ResultadoSentimiento, TipoOpinion,
)
from storage.RepositorioSqlite import EntradaHistorial
from storage.SincronizadorAzureSql import ESQUEMA, ErrorAzureSql, mensaje_error_conexion, obtener_cadena_conexion


def _filas(cursor) -> list[dict]:
    columnas = [columna[0] for columna in cursor.description]
    return [dict(zip(columnas, fila)) for fila in cursor.fetchall()]


def _id_siguiente(cursor, tabla: str) -> int:
    # El bloqueo exclusivo evita que dos escrituras elijan el mismo ID.
    cursor.execute(f"SELECT ISNULL(MAX(id), 0) + 1 FROM dbo.app_{tabla} WITH (TABLOCKX, HOLDLOCK)")
    return int(cursor.fetchone()[0])


class RepositorioAzureSql:
    def __init__(self, ruta: Path, *, cadena_conexion: str | None = None, conectar=None):
        self.ruta = Path(ruta)  # Ubicación local de los informes y de una migración posterior.
        self.cadena_conexion = cadena_conexion
        self.conectar = conectar

    @contextmanager
    def conexion(self):
        cadena = self.cadena_conexion or obtener_cadena_conexion()
        conectar = self.conectar
        if conectar is None:
            try:
                from mssql_python import connect as conectar
            except ImportError as error:
                raise ErrorAzureSql("Instala mssql-python en .venv para usar Azure SQL.") from error
        try:
            conexion = conectar(cadena)
        except Exception as error:
            raise ErrorAzureSql(mensaje_error_conexion(error)) from error
        try:
            cursor = conexion.cursor()
            try:
                for sentencia in ESQUEMA:
                    cursor.execute(sentencia)
                yield cursor
                conexion.commit()
            except Exception as error:
                conexion.rollback()
                if isinstance(error, (ValueError, ErrorAzureSql)):
                    raise
                raise ErrorAzureSql("No se pudo consultar o guardar en Azure SQL.") from error
            finally:
                cursor.close()
        finally:
            conexion.close()

    def guardar_recoleccion(self, resultado: ResultadoRecoleccion) -> int:
        fuente = resultado.fuente
        with self.conexion() as cursor:
            identificador = _id_siguiente(cursor, "recolecciones")
            cursor.execute(
                """INSERT INTO dbo.app_recolecciones
                   (id, plataforma, url, tipo, titulo, autor, fecha)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (identificador, fuente.plataforma.value, fuente.url,
                 fuente.tipo_opinion.value, resultado.titulo, resultado.autor,
                 datetime.now(timezone.utc).isoformat()),
            )
            for posicion, opinion in enumerate(resultado.opiniones):
                datos = (opinion.identificador_externo, opinion.texto,
                         opinion.fecha_publicacion.isoformat() if opinion.fecha_publicacion else None,
                         opinion.recomienda)
                origen = fuente.url if opinion.identificador_externo is None else ""
                huella = sha256(dumps((fuente.plataforma.value, origen, datos)).encode("utf-8")).hexdigest()
                cursor.execute("SELECT id FROM dbo.app_opiniones WHERE huella = ?", (huella,))
                fila = cursor.fetchone()
                if fila is None:
                    opinion_id = _id_siguiente(cursor, "opiniones")
                    cursor.execute(
                        """INSERT INTO dbo.app_opiniones
                           (id, huella, identificador_externo, texto, fecha_publicacion, recomienda)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (opinion_id, huella, *datos),
                    )
                else:
                    opinion_id = int(fila[0])
                cursor.execute(
                    """INSERT INTO dbo.app_recoleccion_opiniones
                       (recoleccion_id, posicion, opinion_id) VALUES (?, ?, ?)""",
                    (identificador, posicion, opinion_id),
                )
            return identificador

    def listar_historial(self) -> list[EntradaHistorial]:
        with self.conexion() as cursor:
            cursor.execute("""SELECT r.id, r.plataforma, r.titulo, r.fecha,
                              (SELECT COUNT(*) FROM dbo.app_recoleccion_opiniones AS ro
                               WHERE ro.recoleccion_id = r.id) AS cantidad
                              FROM dbo.app_recolecciones AS r
                              ORDER BY r.id DESC""")
            filas = _filas(cursor)
        return [EntradaHistorial(int(fila["id"]), Plataforma(fila["plataforma"]),
                                 fila["titulo"], datetime.fromisoformat(fila["fecha"]),
                                 int(fila["cantidad"])) for fila in filas]

    def obtener_recoleccion(self, identificador: int) -> ResultadoRecoleccion | None:
        with self.conexion() as cursor:
            cursor.execute("SELECT * FROM dbo.app_recolecciones WHERE id = ?", (identificador,))
            filas = _filas(cursor)
            if not filas:
                return None
            fila = filas[0]
            cursor.execute("""SELECT o.identificador_externo, o.texto,
                              o.fecha_publicacion, o.recomienda
                              FROM dbo.app_recoleccion_opiniones AS ro
                              JOIN dbo.app_opiniones AS o ON o.id = ro.opinion_id
                              WHERE ro.recoleccion_id = ? ORDER BY ro.posicion""", (identificador,))
            filas_opiniones = _filas(cursor)
        opiniones = tuple(Opinion(
            texto=opinion["texto"], identificador_externo=opinion["identificador_externo"],
            fecha_publicacion=(datetime.fromisoformat(opinion["fecha_publicacion"])
                               if opinion["fecha_publicacion"] else None),
            recomienda=(bool(opinion["recomienda"]) if opinion["recomienda"] is not None else None),
        ) for opinion in filas_opiniones)
        fuente = Fuente(fila["url"], Plataforma(fila["plataforma"]), TipoOpinion(fila["tipo"]))
        return ResultadoRecoleccion(fuente, fila["titulo"], fila["autor"], opiniones)

    def guardar_analisis(self, identificador: int, resultados: list[ResultadoSentimiento]) -> int:
        recoleccion = self.obtener_recoleccion(identificador)
        if recoleccion is None or tuple(r.opinion for r in resultados) != recoleccion.opiniones:
            raise ValueError("El análisis debe corresponder a las opiniones de la recolección.")
        datos = [{
            "sentimiento": resultado.sentimiento,
            "aspectos": [asdict(aspecto) for aspecto in resultado.aspectos],
            "error": resultado.error,
            "frases_clave": resultado.frases_clave,
            "error_frases": resultado.error_frases,
        } for resultado in resultados]
        with self.conexion() as cursor:
            analisis_id = _id_siguiente(cursor, "analisis")
            cursor.execute("""INSERT INTO dbo.app_analisis
                              (id, recoleccion_id, fecha, resultados)
                              VALUES (?, ?, ?, ?)""",
                           (analisis_id, identificador, datetime.now(timezone.utc).isoformat(),
                            dumps(datos, ensure_ascii=False)))
            return analisis_id

    def obtener_ultimo_analisis(
        self, identificador: int, recoleccion: ResultadoRecoleccion,
    ) -> AnalisisGuardado | None:
        with self.conexion() as cursor:
            cursor.execute("""SELECT TOP (1) id, fecha, resultados FROM dbo.app_analisis
                              WHERE recoleccion_id = ? ORDER BY id DESC""", (identificador,))
            filas = _filas(cursor)
        if not filas:
            return None
        fila = filas[0]
        resultados = tuple(ResultadoSentimiento(
            opinion=opinion, sentimiento=datos["sentimiento"],
            aspectos=tuple(Aspecto(**aspecto) for aspecto in datos["aspectos"]),
            error=datos["error"],
            frases_clave=(tuple(datos["frases_clave"]) if datos.get("frases_clave") is not None else None),
            error_frases=datos.get("error_frases"),
        ) for opinion, datos in zip(recoleccion.opiniones, loads(fila["resultados"]), strict=True))
        return AnalisisGuardado(int(fila["id"]), datetime.fromisoformat(fila["fecha"]), resultados)

    def guardar_comparacion(
        self, analisis: AnalisisGuardado, modelo: str,
        resultados: tuple[ResultadoComparacion, ...],
    ) -> int:
        if not modelo or tuple(r.opinion for r in resultados) != tuple(r.opinion for r in analisis.resultados):
            raise ValueError("La comparación debe corresponder al análisis guardado.")
        datos = [{"sentimiento_local": r.sentimiento_local, "confianza": r.confianza} for r in resultados]
        with self.conexion() as cursor:
            cursor.execute("SELECT 1 FROM dbo.app_analisis WHERE id = ?", (analisis.identificador,))
            if cursor.fetchone() is None:
                raise ValueError("El análisis no existe en el historial.")
            comparacion_id = _id_siguiente(cursor, "comparaciones_locales")
            cursor.execute("""INSERT INTO dbo.app_comparaciones_locales
                              (id, analisis_id, fecha, modelo, resultados)
                              VALUES (?, ?, ?, ?, ?)""",
                           (comparacion_id, analisis.identificador,
                            datetime.now(timezone.utc).isoformat(), modelo,
                            dumps(datos, ensure_ascii=False)))
            return comparacion_id

    def obtener_ultima_comparacion(self, analisis: AnalisisGuardado) -> ComparacionGuardada | None:
        with self.conexion() as cursor:
            cursor.execute("""SELECT TOP (1) id, fecha, modelo, resultados
                              FROM dbo.app_comparaciones_locales
                              WHERE analisis_id = ? ORDER BY id DESC""", (analisis.identificador,))
            filas = _filas(cursor)
        if not filas:
            return None
        fila = filas[0]
        resultados = tuple(ResultadoComparacion(
            resultado.opinion, resultado.sentimiento,
            prediccion["sentimiento_local"], prediccion["confianza"],
        ) for resultado, prediccion in zip(
            analisis.resultados, loads(fila["resultados"]), strict=True,
        ))
        return ComparacionGuardada(int(fila["id"]), datetime.fromisoformat(fila["fecha"]),
                                   fila["modelo"], resultados)
