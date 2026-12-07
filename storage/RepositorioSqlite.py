from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from hashlib import sha256
from json import dumps, loads
from pathlib import Path
import sqlite3

from domain.Modelos import (
    AnalisisGuardado,
    Aspecto,
    ComparacionGuardada,
    Fuente,
    Opinion,
    Plataforma,
    ResultadoRecoleccion,
    ResultadoComparacion,
    ResultadoSentimiento,
    TipoOpinion,
)


@dataclass(frozen=True)
class EntradaHistorial:
    identificador: int
    plataforma: Plataforma
    titulo: str
    fecha: datetime
    cantidad: int


class RepositorioSqlite:
    def __init__(self, ruta: Path):
        self.ruta = ruta

    @contextmanager
    def conexion(self):
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.ruta)) as conexion:
            conexion.row_factory = sqlite3.Row
            conexion.execute("PRAGMA foreign_keys = ON")
            with conexion:
                conexion.executescript("""
                    CREATE TABLE IF NOT EXISTS recolecciones (
                        id INTEGER PRIMARY KEY,
                        plataforma TEXT NOT NULL,
                        url TEXT NOT NULL,
                        tipo TEXT NOT NULL,
                        titulo TEXT NOT NULL,
                        autor TEXT,
                        fecha TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS opiniones (
                        id INTEGER PRIMARY KEY,
                        huella TEXT NOT NULL UNIQUE,
                        identificador_externo TEXT,
                        texto TEXT NOT NULL,
                        fecha_publicacion TEXT,
                        recomienda INTEGER
                    );
                    CREATE TABLE IF NOT EXISTS recoleccion_opiniones (
                        recoleccion_id INTEGER NOT NULL REFERENCES recolecciones(id),
                        posicion INTEGER NOT NULL,
                        opinion_id INTEGER NOT NULL REFERENCES opiniones(id),
                        PRIMARY KEY (recoleccion_id, posicion)
                    );
                    CREATE TABLE IF NOT EXISTS analisis (
                        id INTEGER PRIMARY KEY,
                        recoleccion_id INTEGER NOT NULL REFERENCES recolecciones(id),
                        fecha TEXT NOT NULL,
                        resultados TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS indice_analisis_recoleccion
                    ON analisis (recoleccion_id, id);
                    CREATE TABLE IF NOT EXISTS comparaciones_locales (
                        id INTEGER PRIMARY KEY,
                        analisis_id INTEGER NOT NULL REFERENCES analisis(id),
                        fecha TEXT NOT NULL,
                        modelo TEXT NOT NULL,
                        resultados TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS indice_comparacion_analisis
                    ON comparaciones_locales (analisis_id, id);
                """)
                yield conexion

    def guardar_recoleccion(self, resultado: ResultadoRecoleccion) -> int:
        fuente = resultado.fuente
        with self.conexion() as conexion:
            identificador = conexion.execute(
                """INSERT INTO recolecciones (plataforma, url, tipo, titulo, autor, fecha)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (fuente.plataforma.value, fuente.url, fuente.tipo_opinion.value,
                 resultado.titulo, resultado.autor, datetime.now(timezone.utc).isoformat()),
            ).lastrowid

            for posicion, opinion in enumerate(resultado.opiniones):
                fecha = opinion.fecha_publicacion
                datos = (opinion.identificador_externo, opinion.texto,
                         fecha.isoformat() if fecha else None, opinion.recomienda)
                origen = fuente.url if opinion.identificador_externo is None else ""
                huella = sha256(
                    dumps((fuente.plataforma.value, origen, datos)).encode("utf-8")
                ).hexdigest()
                conexion.execute(
                    """INSERT INTO opiniones
                       (huella, identificador_externo, texto, fecha_publicacion, recomienda)
                       VALUES (?, ?, ?, ?, ?) ON CONFLICT(huella) DO NOTHING""",
                    (huella, *datos),
                )
                conexion.execute(
                    """INSERT INTO recoleccion_opiniones (recoleccion_id, posicion, opinion_id)
                       SELECT ?, ?, id FROM opiniones WHERE huella = ?""",
                    (identificador, posicion, huella),
                )
            return identificador

    def listar_historial(self) -> list[EntradaHistorial]:
        with self.conexion() as conexion:
            filas = conexion.execute("""
                SELECT r.id, r.plataforma, r.titulo, r.fecha, COUNT(ro.posicion) AS cantidad
                FROM recolecciones AS r
                LEFT JOIN recoleccion_opiniones AS ro ON ro.recoleccion_id = r.id
                GROUP BY r.id
                ORDER BY r.id DESC
            """)
            return [
                EntradaHistorial(fila["id"], Plataforma(fila["plataforma"]), fila["titulo"],
                                 datetime.fromisoformat(fila["fecha"]), fila["cantidad"])
                for fila in filas
            ]

    def obtener_recoleccion(self, identificador: int) -> ResultadoRecoleccion | None:
        with self.conexion() as conexion:
            fila = conexion.execute(
                "SELECT * FROM recolecciones WHERE id = ?", (identificador,)
            ).fetchone()
            if fila is None:
                return None

            filas_opiniones = conexion.execute("""
                SELECT o.* FROM recoleccion_opiniones AS ro
                JOIN opiniones AS o ON o.id = ro.opinion_id
                WHERE ro.recoleccion_id = ?
                ORDER BY ro.posicion
            """, (identificador,))
            opiniones = []
            for opinion in filas_opiniones:
                fecha = opinion["fecha_publicacion"]
                recomienda = opinion["recomienda"]
                opiniones.append(Opinion(
                    texto=opinion["texto"],
                    identificador_externo=opinion["identificador_externo"],
                    fecha_publicacion=datetime.fromisoformat(fecha) if fecha else None,
                    recomienda=bool(recomienda) if recomienda is not None else None,
                ))
            fuente = Fuente(fila["url"], Plataforma(fila["plataforma"]), TipoOpinion(fila["tipo"]))
            return ResultadoRecoleccion(fuente, fila["titulo"], fila["autor"], tuple(opiniones))


    def guardar_analisis(
        self, identificador: int, resultados: list[ResultadoSentimiento]
    ) -> int:
        recoleccion = self.obtener_recoleccion(identificador)
        if recoleccion is None or tuple(r.opinion for r in resultados) != recoleccion.opiniones:
            raise ValueError("El análisis debe corresponder a las opiniones de la recolección.")

        datos = [
            {
                "sentimiento": resultado.sentimiento,
                "aspectos": [asdict(aspecto) for aspecto in resultado.aspectos],
                "error": resultado.error,
                "frases_clave": resultado.frases_clave,
                "error_frases": resultado.error_frases,
            }
            for resultado in resultados
        ]
        with self.conexion() as conexion:
            return conexion.execute(
                """INSERT INTO analisis (recoleccion_id, fecha, resultados)
                   VALUES (?, ?, ?)""",
                (identificador, datetime.now(timezone.utc).isoformat(), dumps(datos, ensure_ascii=False)),
            ).lastrowid

    def obtener_ultimo_analisis(
        self, identificador: int, recoleccion: ResultadoRecoleccion
    ) -> AnalisisGuardado | None:
        with self.conexion() as conexion:
            fila = conexion.execute(
                """SELECT id, fecha, resultados FROM analisis
                   WHERE recoleccion_id = ? ORDER BY id DESC LIMIT 1""",
                (identificador,),
            ).fetchone()

        if fila is None:
            return None

        resultados = tuple(
            ResultadoSentimiento(
                opinion=opinion,
                sentimiento=datos["sentimiento"],
                aspectos=tuple(Aspecto(**aspecto) for aspecto in datos["aspectos"]),
                error=datos["error"],
                frases_clave=(tuple(datos["frases_clave"])
                              if datos.get("frases_clave") is not None else None),
                error_frases=datos.get("error_frases"),
            )
            for opinion, datos in zip(recoleccion.opiniones, loads(fila["resultados"]), strict=True)
        )
        return AnalisisGuardado(fila["id"], datetime.fromisoformat(fila["fecha"]), resultados)

    def guardar_comparacion(
        self, analisis: AnalisisGuardado, modelo: str,
        resultados: tuple[ResultadoComparacion, ...],
    ) -> int:
        if not modelo or tuple(resultado.opinion for resultado in resultados) != tuple(
            resultado.opinion for resultado in analisis.resultados
        ):
            raise ValueError("La comparación debe corresponder al análisis guardado.")
        datos = [
            {"sentimiento_local": resultado.sentimiento_local, "confianza": resultado.confianza}
            for resultado in resultados
        ]
        with self.conexion() as conexion:
            if conexion.execute("SELECT 1 FROM analisis WHERE id = ?", (analisis.identificador,)).fetchone() is None:
                raise ValueError("El análisis no existe en el historial.")
            return conexion.execute(
                """INSERT INTO comparaciones_locales (analisis_id, fecha, modelo, resultados)
                   VALUES (?, ?, ?, ?)""",
                (analisis.identificador, datetime.now(timezone.utc).isoformat(), modelo,
                 dumps(datos, ensure_ascii=False)),
            ).lastrowid

    def obtener_ultima_comparacion(self, analisis: AnalisisGuardado) -> ComparacionGuardada | None:
        with self.conexion() as conexion:
            fila = conexion.execute(
                """SELECT id, fecha, modelo, resultados FROM comparaciones_locales
                   WHERE analisis_id = ? ORDER BY id DESC LIMIT 1""",
                (analisis.identificador,),
            ).fetchone()
        if fila is None:
            return None
        datos = loads(fila["resultados"])
        resultados = tuple(
            ResultadoComparacion(
                resultado.opinion, resultado.sentimiento,
                prediccion["sentimiento_local"], prediccion["confianza"],
            )
            for resultado, prediccion in zip(analisis.resultados, datos, strict=True)
        )
        return ComparacionGuardada(
            fila["id"], datetime.fromisoformat(fila["fecha"]), fila["modelo"], resultados
        )
