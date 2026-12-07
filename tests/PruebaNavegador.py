from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from collectors.Navegador import abrir_contexto_visible, abrir_navegador


class PruebaNavegador(TestCase):
    def test_usa_chrome_instalado_si_falta_chromium(self):
        with TemporaryDirectory() as directorio:
            motor = Mock()
            motor.chromium.executable_path = str(Path(directorio) / "chromium.exe")

            abrir_navegador(motor)

            motor.chromium.launch.assert_called_once_with(headless=True, channel="chrome")

    def test_prefiere_chromium_si_esta_instalado(self):
        with TemporaryDirectory() as directorio:
            ejecutable = Path(directorio) / "chromium.exe"
            ejecutable.touch()
            motor = Mock()
            motor.chromium.executable_path = str(ejecutable)

            abrir_navegador(motor, visible=True)

            motor.chromium.launch.assert_called_once_with(headless=False)

    def test_perfil_visible_usa_chrome_y_directorio_separado(self):
        with TemporaryDirectory() as directorio:
            ruta_perfil = Path(directorio) / "tiktok"
            motor = Mock()
            motor.chromium.executable_path = str(Path(directorio) / "chromium.exe")

            abrir_contexto_visible(motor, ruta_perfil)

            self.assertTrue(ruta_perfil.is_dir())
            motor.chromium.launch_persistent_context.assert_called_once_with(
                str(ruta_perfil), headless=False, locale="en-US", channel="chrome"
            )
