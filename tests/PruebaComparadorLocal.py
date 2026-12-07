from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from analysis.ComparadorLocal import ErrorComparacionLocal, comparar_sentimientos, preparar_texto
from domain.Modelos import Fuente, Opinion, Plataforma, ResultadoRecoleccion, ResultadoSentimiento, TipoOpinion
from storage.RepositorioSqlite import RepositorioSqlite


class PruebaComparadorLocal(TestCase):
    def test_compara_y_reabre_resultados_sin_alterar_analisis_azure(self):
        with TemporaryDirectory() as directorio:
            repositorio = RepositorioSqlite(Path(directorio) / "historial.sqlite3")
            fuente = Fuente("https://youtu.be/jNQXAC9IVRw", Plataforma.YOUTUBE, TipoOpinion.COMENTARIO)
            opiniones = (Opinion("Me gusta @usuario"), Opinion("No me gusta http://ejemplo.org"))
            identificador = repositorio.guardar_recoleccion(
                ResultadoRecoleccion(fuente, "Video", None, opiniones)
            )
            repositorio.guardar_analisis(identificador, [
                ResultadoSentimiento(opiniones[0], "positive"),
                ResultadoSentimiento(opiniones[1], "mixed"),
            ])
            recoleccion = repositorio.obtener_recoleccion(identificador)
            analisis = repositorio.obtener_ultimo_analisis(identificador, recoleccion)
            clasificador = Mock(return_value=[
                {"label": "Positive", "score": 0.8},
                {"label": "Negative", "score": 0.9},
            ])

            resultados = comparar_sentimientos(analisis, clasificador=clasificador)
            repositorio.guardar_comparacion(analisis, "modelo-de-prueba", resultados)
            guardada = repositorio.obtener_ultima_comparacion(analisis)

            self.assertEqual(clasificador.call_args.args[0], [
                "Me gusta @user", "No me gusta http",
            ])
            self.assertEqual([resultado.coincide for resultado in guardada.resultados], [True, None])
            self.assertEqual(guardada.resultados[1].confianza, 0.9)
            self.assertEqual(guardada.modelo, "modelo-de-prueba")
            self.assertEqual(
                repositorio.obtener_ultimo_analisis(identificador, recoleccion).resultados,
                analisis.resultados,
            )

    def test_rechaza_prediccion_invalida(self):
        from domain.Modelos import AnalisisGuardado

        opinion = Opinion("Comentario")
        analisis = AnalisisGuardado(
            1, datetime(2026, 12, 4, tzinfo=timezone.utc),
            (ResultadoSentimiento(opinion, "neutral"),),
        )
        with self.assertRaisesRegex(ErrorComparacionLocal, "predicciones inválidas"):
            comparar_sentimientos(analisis, clasificador=Mock(return_value=[
                {"label": "desconocido", "score": 0.5},
            ]))

    def test_prepara_menciones_y_enlaces(self):
        self.assertEqual(preparar_texto("Hola @persona https://ejemplo.org"), "Hola @user http")
