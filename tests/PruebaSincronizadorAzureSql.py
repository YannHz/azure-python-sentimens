from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from domain.Modelos import Fuente, Opinion, Plataforma, ResultadoComparacion, ResultadoRecoleccion, ResultadoSentimiento, TipoOpinion
from storage.RepositorioSqlite import RepositorioSqlite
from storage.SincronizadorAzureSql import ErrorAzureSql, comprobar_conexion, mensaje_error_conexion, obtener_cadena_conexion, sincronizar_historial


class CursorSimulado:
    def __init__(self):
        self.consultas = []
        self.cerrado = False

    def execute(self, sentencia, parametros=None):
        self.consultas.append((sentencia, parametros))

    def close(self):
        self.cerrado = True

    def fetchall(self):
        return []


class ConexionSimulada:
    def __init__(self):
        self.cursor_sql = CursorSimulado()
        self.confirmado = False
        self.revertido = False
        self.cerrado = False

    def cursor(self):
        return self.cursor_sql

    def commit(self):
        self.confirmado = True

    def rollback(self):
        self.revertido = True

    def close(self):
        self.cerrado = True


class PruebaSincronizadorAzureSql(TestCase):
    def test_traduce_bloqueo_de_ip_sin_mostrar_credenciales(self):
        class ErrorNativo(Exception):
            native_error = 40615

        error = RuntimeError("PWD=secreto")
        error.__cause__ = ErrorNativo("PWD=secreto")
        mensaje = mensaje_error_conexion(error)
        self.assertIn("IP", mensaje)
        self.assertNotIn("secreto", mensaje)

    def test_comprueba_conexion_sin_escritura(self):
        class Cursor:
            def execute(self, sentencia):
                self.sentencia = sentencia

            def fetchone(self):
                return ("azurepy_db",)

            def close(self):
                pass

        class Conexion:
            def cursor(self):
                return Cursor()

            def close(self):
                pass

        self.assertEqual("azurepy_db", comprobar_conexion(
            cadena_conexion="Server=simulado;", conectar=lambda _: Conexion(),
        ))

    def test_migra_historial_con_analisis_y_comparacion(self):
        with TemporaryDirectory() as directorio:
            repositorio = RepositorioSqlite(Path(directorio) / "historial.sqlite3")
            opinion = Opinion("Me gustó", "c1")
            fuente = Fuente("https://youtu.be/jNQXAC9IVRw", Plataforma.YOUTUBE, TipoOpinion.COMENTARIO)
            identificador = repositorio.guardar_recoleccion(
                ResultadoRecoleccion(fuente, "Video", "Canal", (opinion,))
            )
            repositorio.guardar_analisis(identificador, [ResultadoSentimiento(opinion, "positive")])
            recoleccion = repositorio.obtener_recoleccion(identificador)
            analisis = repositorio.obtener_ultimo_analisis(identificador, recoleccion)
            repositorio.guardar_comparacion(analisis, "modelo de prueba", (
                ResultadoComparacion(opinion, "positive", "positive", 0.9),
            ))
            conexion = ConexionSimulada()
            resumen = sincronizar_historial(
                repositorio.ruta, cadena_conexion="Server=ejemplo;Database=prueba;",
                conectar=lambda _: conexion,
            )
            self.assertEqual((1, 1, 1, 1, 1), tuple(vars(resumen).values()))
            self.assertTrue(conexion.confirmado)
            self.assertTrue(conexion.cerrado)
            self.assertTrue(conexion.cursor_sql.cerrado)
            inserciones = [consulta for consulta, _ in conexion.cursor_sql.consultas if consulta.startswith("INSERT")]
            self.assertEqual(5, len(inserciones))
            self.assertTrue(all("WHERE NOT EXISTS" in consulta for consulta in inserciones))

    def test_falta_configuracion_sin_filtrar_credenciales(self):
        with patch("storage.SincronizadorAzureSql.load_dotenv"), patch(
            "storage.SincronizadorAzureSql.getenv", return_value=None
        ):
            with self.assertRaisesRegex(ErrorAzureSql, "AZURE_SQL_CONNECTIONSTRING"):
                obtener_cadena_conexion()
