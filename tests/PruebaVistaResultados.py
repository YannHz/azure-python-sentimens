from datetime import datetime, timezone
from os import environ
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from domain.Modelos import Fuente, Opinion, Plataforma, ResultadoComparacion, ResultadoRecoleccion, ResultadoSentimiento, TipoOpinion
from storage.RepositorioSqlite import RepositorioSqlite
from ui.VistaResultados import VentanaResultados


class PruebaVistaResultados(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.aplicacion = QApplication.instance() or QApplication([])

    def test_abre_analisis_guardado_y_filtra_opiniones(self):
        with TemporaryDirectory() as directorio:
            repositorio = RepositorioSqlite(Path(directorio) / "historial.sqlite3")
            fuente = Fuente("https://youtu.be/jNQXAC9IVRw", Plataforma.YOUTUBE, TipoOpinion.COMENTARIO)
            opiniones = (
                Opinion("Me gustó", "uno", datetime(2026, 1, 1, tzinfo=timezone.utc)),
                Opinion("No me gustó", "dos", datetime(2026, 1, 2, tzinfo=timezone.utc)),
            )
            identificador = repositorio.guardar_recoleccion(
                ResultadoRecoleccion(fuente, "Video", "Canal", opiniones)
            )
            repositorio.guardar_analisis(identificador, [
                ResultadoSentimiento(opiniones[0], "positive", frases_clave=("edición",)),
                ResultadoSentimiento(opiniones[1], "negative", frases_clave=("intro",)),
            ])
            recoleccion = repositorio.obtener_recoleccion(identificador)
            analisis = repositorio.obtener_ultimo_analisis(identificador, recoleccion)
            repositorio.guardar_comparacion(analisis, "modelo de prueba", (
                ResultadoComparacion(opiniones[0], "positive", "positive", 0.9),
                ResultadoComparacion(opiniones[1], "negative", "neutral", 0.8),
            ))

            ventana = VentanaResultados(repositorio)
            self.assertEqual(ventana.historial.count(), 1)
            self.assertEqual(ventana.tabla.rowCount(), 2)
            self.assertTrue(ventana.boton_exportar.isEnabled())
            self.assertEqual(ventana.contadores["positive"].text(), "1")
            self.assertEqual(ventana.porcentajes["negative"].text(), "50 %")
            self.assertIn("edición", ventana.texto_temas.text())
            self.assertIn("1 de 2", ventana.texto_comparacion.text())
            self.assertIn("modelo de prueba", ventana.texto_comparacion.text())
            self.assertEqual("Positivo · 90%", ventana.tabla.item(0, 3).text())

            ventana.buscar.setText("gustó")
            ventana.filtro.setCurrentIndex(3)
            self.assertEqual(ventana.tabla.rowCount(), 1)
            self.assertEqual(ventana.tabla.item(0, 1).text(), "No me gustó")
            ruta_csv = Path(directorio) / "salida.csv"
            with patch("ui.VistaResultados.QFileDialog.getSaveFileName",
                       return_value=(str(ruta_csv), "CSV")), \
                 patch("ui.VistaResultados.QDialog.exec"):
                ventana._exportar("csv")
            self.assertTrue(ruta_csv.is_file())
            self.assertIn("salida.csv", ventana.statusBar().currentMessage())
            ventana.close()
