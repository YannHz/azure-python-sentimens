from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from domain.Modelos import Fuente, Opinion, Plataforma, ResultadoComparacion, ResultadoRecoleccion, ResultadoSentimiento, TipoOpinion
from storage.ConfiguracionLocal import ConfiguracionLocal
from storage.RepositorioActual import crear_repositorio
from storage.RepositorioAzureSql import RepositorioAzureSql
from storage.RepositorioSqlite import RepositorioSqlite


class CursorSimulado:
    def __init__(self, datos):
        self.datos = datos
        self.description = None
        self.resultado = []

    def execute(self, sentencia, parametros=()):
        parametros = parametros or ()
        texto = " ".join(sentencia.split())
        self.resultado = []
        self.description = None
        if "SELECT ISNULL(MAX(id)" in texto:
            tabla = texto.split("dbo.app_")[1].split()[0]
            self.resultado = [(max(self.datos[tabla], default=0) + 1,)]
        elif texto.startswith("INSERT INTO dbo.app_recolecciones"):
            claves = ("id", "plataforma", "url", "tipo", "titulo", "autor", "fecha")
            self.datos["recolecciones"][parametros[0]] = dict(zip(claves, parametros))
        elif texto.startswith("INSERT INTO dbo.app_opiniones"):
            claves = ("id", "huella", "identificador_externo", "texto", "fecha_publicacion", "recomienda")
            self.datos["opiniones"][parametros[0]] = dict(zip(claves, parametros))
        elif texto.startswith("INSERT INTO dbo.app_recoleccion_opiniones"):
            self.datos["vinculos"].append(tuple(parametros))
        elif texto.startswith("INSERT INTO dbo.app_analisis"):
            claves = ("id", "recoleccion_id", "fecha", "resultados")
            self.datos["analisis"][parametros[0]] = dict(zip(claves, parametros))
        elif texto.startswith("INSERT INTO dbo.app_comparaciones_locales"):
            claves = ("id", "analisis_id", "fecha", "modelo", "resultados")
            self.datos["comparaciones_locales"][parametros[0]] = dict(zip(claves, parametros))
        elif texto.startswith("SELECT id FROM dbo.app_opiniones WHERE huella"):
            self.resultado = [(fila["id"],) for fila in self.datos["opiniones"].values()
                              if fila["huella"] == parametros[0]]
        elif texto.startswith("SELECT * FROM dbo.app_recolecciones WHERE id"):
            self._filas([self.datos["recolecciones"][parametros[0]]]
                         if parametros[0] in self.datos["recolecciones"] else [],
                        ("id", "plataforma", "url", "tipo", "titulo", "autor", "fecha"))
        elif texto.startswith("SELECT o.identificador_externo"):
            ids = [v[2] for v in sorted(self.datos["vinculos"], key=lambda v: v[1]) if v[0] == parametros[0]]
            self._filas([self.datos["opiniones"][opinion_id] for opinion_id in ids],
                        ("identificador_externo", "texto", "fecha_publicacion", "recomienda"))
        elif texto.startswith("SELECT r.id, r.plataforma"):
            filas = []
            for fila in sorted(self.datos["recolecciones"].values(), key=lambda f: -f["id"]):
                filas.append({**fila, "cantidad": sum(v[0] == fila["id"] for v in self.datos["vinculos"])})
            self._filas(filas, ("id", "plataforma", "titulo", "fecha", "cantidad"))
        elif texto.startswith("SELECT TOP (1) id, fecha, resultados FROM dbo.app_analisis"):
            filas = [fila for fila in self.datos["analisis"].values() if fila["recoleccion_id"] == parametros[0]]
            self._filas(sorted(filas, key=lambda f: -f["id"])[:1], ("id", "fecha", "resultados"))
        elif texto.startswith("SELECT TOP (1) id, fecha, modelo, resultados"):
            filas = [fila for fila in self.datos["comparaciones_locales"].values()
                     if fila["analisis_id"] == parametros[0]]
            self._filas(sorted(filas, key=lambda f: -f["id"])[:1],
                        ("id", "fecha", "modelo", "resultados"))
        elif texto.startswith("SELECT 1 FROM dbo.app_analisis WHERE id"):
            self.resultado = [(1,)] if parametros[0] in self.datos["analisis"] else []
        elif not texto.startswith("IF OBJECT_ID"):
            raise AssertionError(texto)
        return self

    def _filas(self, filas, columnas):
        self.description = [(columna,) for columna in columnas]
        self.resultado = [tuple(fila[columna] for columna in columnas) for fila in filas]

    def fetchone(self):
        return self.resultado[0] if self.resultado else None

    def fetchall(self):
        return self.resultado

    def close(self):
        pass


class ConexionSimulada:
    def __init__(self, datos):
        self.datos = datos

    def cursor(self):
        return CursorSimulado(self.datos)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


class PruebaRepositorioAzureSql(TestCase):
    def test_guarda_y_consulta_historial_analisis_y_comparacion(self):
        datos = {nombre: {} for nombre in ("recolecciones", "opiniones", "analisis", "comparaciones_locales")}
        datos["vinculos"] = []
        repositorio = RepositorioAzureSql(
            Path("historial.sqlite3"), cadena_conexion="Server=simulado;",
            conectar=lambda _: ConexionSimulada(datos),
        )
        opinion = Opinion("Buen video", "c1")
        recoleccion = ResultadoRecoleccion(
            Fuente("https://youtu.be/jNQXAC9IVRw", Plataforma.YOUTUBE, TipoOpinion.COMENTARIO),
            "Video", "Canal", (opinion,),
        )
        identificador = repositorio.guardar_recoleccion(recoleccion)
        self.assertEqual(1, identificador)
        self.assertEqual(1, repositorio.listar_historial()[0].cantidad)
        self.assertEqual(recoleccion, repositorio.obtener_recoleccion(identificador))
        self.assertEqual(2, repositorio.guardar_recoleccion(recoleccion))
        self.assertEqual(1, len(datos["opiniones"]))
        self.assertEqual(2, len(repositorio.listar_historial()))
        repositorio.guardar_analisis(identificador, [ResultadoSentimiento(opinion, "positive")])
        analisis = repositorio.obtener_ultimo_analisis(identificador, recoleccion)
        self.assertEqual("positive", analisis.resultados[0].sentimiento)
        repositorio.guardar_comparacion(analisis, "modelo", (
            ResultadoComparacion(opinion, "positive", "neutral", 0.8),
        ))
        comparacion = repositorio.obtener_ultima_comparacion(analisis)
        self.assertEqual("neutral", comparacion.resultados[0].sentimiento_local)
        self.assertFalse(comparacion.resultados[0].coincide)

    def test_seleccion_de_base_persiste_sin_perder_limites(self):
        with TemporaryDirectory() as directorio:
            configuracion = ConfiguracionLocal(Path(directorio) / "configuracion.json")
            ruta = Path(directorio) / "historial.sqlite3"
            self.assertIsInstance(crear_repositorio(ruta, configuracion), RepositorioSqlite)
            configuracion.guardar_almacenamiento("azure_sql")
            recuperada = ConfiguracionLocal(configuracion.ruta)
            self.assertIsInstance(crear_repositorio(ruta, recuperada), RepositorioAzureSql)
            self.assertEqual(200, recuperada.limite(Plataforma.YOUTUBE))
