from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from openpyxl import load_workbook

from domain.Modelos import (
    Fuente, Opinion, Plataforma, ResultadoRecoleccion, ResultadoSentimiento, TipoOpinion,
)
from exports.ExportadorExcel import exportar_excel
from storage.RepositorioSqlite import RepositorioSqlite


class PruebaInformes(TestCase):
    def test_excel_resume_temas_desde_analisis_guardado(self):
        with TemporaryDirectory() as directorio:
            repositorio = RepositorioSqlite(Path(directorio) / "historial.sqlite3")
            fuente = Fuente("https://store.steampowered.com/app/620/", Plataforma.STEAM, TipoOpinion.RESENA)
            opiniones = tuple(
                Opinion(
                    f"Opinión {indice}", str(indice),
                    datetime(2026, 1, 1 if indice < 6 else 2, tzinfo=timezone.utc),
                )
                for indice in range(12)
            )
            recoleccion = ResultadoRecoleccion(fuente, "Portal 2", "Valve", opiniones)
            identificador = repositorio.guardar_recoleccion(recoleccion)
            resultados = [
                ResultadoSentimiento(
                    opinion,
                    "positive" if indice < 6 else "negative",
                    frases_clave=("Puzzle", " puzzle ") if indice < 6 else ("historia",),
                )
                for indice, opinion in enumerate(opiniones)
            ]
            repositorio.guardar_analisis(identificador, resultados)
            reabierta = repositorio.obtener_recoleccion(identificador)
            analisis = repositorio.obtener_ultimo_analisis(identificador, reabierta)
            ruta = Path(directorio) / "informe.xlsx"

            exportar_excel(analisis, reabierta, ruta)

            libro = load_workbook(ruta, read_only=True, data_only=True)
            filas = list(libro["Resumen"].iter_rows(values_only=True))
            self.assertIn(("puzzle", 6, None, None), filas)
            self.assertIn(("historia", 6, None, None), filas)
            self.assertFalse(any("Tendencia temporal" in str(fila) for fila in filas))
            self.assertEqual(libro.sheetnames, ["Resumen", "Detalle"])
            libro.close()
            libro_visual = load_workbook(ruta)
            self.assertEqual(2, len(libro_visual["Resumen"]._charts))
            self.assertTrue(libro_visual["Resumen"].sheet_view.showGridLines)
            self.assertTrue(libro_visual["Detalle"].sheet_view.showGridLines)
            self.assertTrue(all(grafico.type == "col" for grafico in libro_visual["Resumen"]._charts))
            self.assertIsNotNone(libro_visual["Detalle"].auto_filter.ref)
            libro_visual.close()

    def test_excel_explica_ausencia_de_frases_en_analisis_anterior(self):
        with TemporaryDirectory() as directorio:
            fuente = Fuente("https://youtu.be/jNQXAC9IVRw", Plataforma.YOUTUBE, TipoOpinion.COMENTARIO)
            opinion = Opinion("Buen video")
            recoleccion = ResultadoRecoleccion(fuente, "Video", None, (opinion,))
            repositorio = RepositorioSqlite(Path(directorio) / "historial.sqlite3")
            identificador = repositorio.guardar_recoleccion(recoleccion)
            repositorio.guardar_analisis(identificador, [ResultadoSentimiento(opinion, "positive")])
            reabierta = repositorio.obtener_recoleccion(identificador)
            analisis = repositorio.obtener_ultimo_analisis(identificador, reabierta)
            ruta = Path(directorio) / "anterior.xlsx"

            exportar_excel(analisis, reabierta, ruta)

            libro = load_workbook(ruta, read_only=True, data_only=True)
            valores = [fila[0] for fila in libro["Resumen"].iter_rows(values_only=True)]
            self.assertIn("Este análisis no tiene frases clave guardadas.", valores)
            self.assertFalse(any("Tendencia temporal" in str(valor) for valor in valores))
            libro.close()
