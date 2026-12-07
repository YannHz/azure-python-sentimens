from os import environ
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest import TestCase
from unittest.mock import patch

environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from domain.Modelos import Opinion, Plataforma, ResultadoRecoleccion
from storage.ConfiguracionLocal import ConfiguracionLocal
from storage.RepositorioSqlite import RepositorioSqlite
from ui.VentanaPrincipal import VentanaPrincipal


class PruebaVentanaPrincipal(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.aplicacion = QApplication.instance() or QApplication([])

    def test_url_youtube_recolecta_y_guarda_en_historial(self):
        with TemporaryDirectory() as directorio:
            repositorio = RepositorioSqlite(Path(directorio) / "historial.sqlite3")
            configuracion = ConfiguracionLocal(Path(directorio) / "configuracion.json")
            configuracion.guardar_limites({Plataforma.YOUTUBE: 7})
            ventana = VentanaPrincipal(repositorio, configuracion)
            ventana.show()
            ventana.entrada_url.setText("https://youtu.be/jNQXAC9IVRw")
            self.assertTrue(ventana.logo_url.isVisible())
            self.assertEqual("YouTube", ventana.logo_url.toolTip())

            def recolectar(fuente, limite, *, progreso):
                self.assertEqual(7, limite)
                progreso("Cargando comentarios de YouTube…", 1)
                return ResultadoRecoleccion(fuente, "Video", "Canal", (Opinion("Texto", "cid-1"),))

            with patch("ui.VentanaPrincipal.recolectar_youtube", side_effect=recolectar):
                ventana.detectar_enlace()
                plazo = monotonic() + 5
                while ventana.barra_progreso.isVisible() and monotonic() < plazo:
                    self.aplicacion.processEvents()
                self.aplicacion.processEvents()

            self.assertFalse(ventana.barra_progreso.isVisible())
            self.assertIn("1 comentario extraído", ventana.mensaje.text())
            recoleccion = repositorio.obtener_recoleccion(1)
            self.assertEqual(Plataforma.YOUTUBE, recoleccion.fuente.plataforma)
            self.assertEqual("cid-1", recoleccion.opiniones[0].identificador_externo)
            self.assertEqual(1, ventana.ventana_resultados.identificador_actual)
            ventana.ventana_resultados.close()
            ventana.close()

    def test_url_red_recolecta_y_abre_resultado(self):
        casos = (
            ("https://web.facebook.com/groups/123/permalink/456/", Plataforma.FACEBOOK),
            ("https://www.instagram.com/p/ABC123/", Plataforma.INSTAGRAM),
            ("https://x.com/usuario/status/123456789", Plataforma.X),
        )
        for url, plataforma in casos:
            with self.subTest(plataforma=plataforma), TemporaryDirectory() as directorio:
                repositorio = RepositorioSqlite(Path(directorio) / "historial.sqlite3")
                configuracion = ConfiguracionLocal(Path(directorio) / "configuracion.json")
                ventana = VentanaPrincipal(repositorio, configuracion)
                ventana.show()
                ventana.entrada_url.setText(url)

                def recolectar(fuente, limite, *, progreso):
                    self.assertEqual(plataforma, fuente.plataforma)
                    self.assertEqual(200, limite)
                    return ResultadoRecoleccion(fuente, "Publicación", None, (Opinion("Comentario", "123"),))

                with patch("ui.VentanaPrincipal.recolectar_red", side_effect=recolectar):
                    ventana.detectar_enlace()
                    plazo = monotonic() + 5
                    while ventana.barra_progreso.isVisible() and monotonic() < plazo:
                        self.aplicacion.processEvents()
                    self.aplicacion.processEvents()
                self.assertEqual(plataforma, repositorio.obtener_recoleccion(1).fuente.plataforma)
                self.assertEqual(1, ventana.ventana_resultados.identificador_actual)
                ventana.ventana_resultados.close()
                ventana.close()

    def test_resultado_vacio_no_se_guarda(self):
        with TemporaryDirectory() as directorio:
            repositorio = RepositorioSqlite(Path(directorio) / "historial.sqlite3")
            ventana = VentanaPrincipal(repositorio, ConfiguracionLocal(Path(directorio) / "config.json"))
            ventana.show()
            ventana.entrada_url.setText("https://x.com/usuario/status/123456789")

            def recolectar(fuente, limite, *, progreso):
                return ResultadoRecoleccion(fuente, "Publicación", None, ())

            with patch("ui.VentanaPrincipal.recolectar_red", side_effect=recolectar):
                ventana.detectar_enlace()
                plazo = monotonic() + 5
                while ventana.barra_progreso.isVisible() and monotonic() < plazo:
                    self.aplicacion.processEvents()
                self.aplicacion.processEvents()
            self.assertIsNone(ventana.ventana_resultados)
            self.assertIn("No se guardó", ventana.mensaje.text())
            ventana.close()

    def test_inicio_resultados_historial_y_ajustes_comparten_ventana(self):
        with TemporaryDirectory() as directorio:
            repositorio = RepositorioSqlite(Path(directorio) / "historial.sqlite3")
            configuracion = ConfiguracionLocal(Path(directorio) / "configuracion.json")
            ventana = VentanaPrincipal(repositorio, configuracion)
            ventana.show()

            ventana.abrir_resultados()
            self.assertIs(ventana.vistas.currentWidget(), ventana.ventana_resultados)
            self.assertFalse(ventana.ventana_resultados.isWindow())
            self.assertFalse(ventana.ventana_resultados.panel_historial.isVisible())
            ventana.ventana_resultados.boton_historial.click()
            self.assertTrue(ventana.ventana_resultados.panel_historial.isVisible())
            ventana.ventana_resultados.boton_volver.click()
            self.assertIs(ventana.vistas.currentWidget(), ventana.vista_inicio)

            ventana.abrir_ajustes()
            self.assertIs(ventana.vistas.currentWidget(), ventana.ventana_ajustes)
            self.assertFalse(ventana.ventana_ajustes.isWindow())
            ventana.ventana_ajustes.volver_solicitado.emit()
            self.assertIs(ventana.vistas.currentWidget(), ventana.vista_inicio)
            ventana.close()
