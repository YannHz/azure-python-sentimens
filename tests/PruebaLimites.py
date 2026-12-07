from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from collectors.ConectorYouTube import recolectar_comentarios
from domain.Modelos import Fuente, Plataforma, TipoOpinion
from storage.ConfiguracionLocal import ConfiguracionLocal, LIMITES_MAXIMOS
from unittest.mock import patch


class PruebaLimites(TestCase):
    def test_todas_las_fuentes_admiten_doscientos_y_persisten(self):
        with TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "configuracion.json"
            configuracion = ConfiguracionLocal(ruta)
            self.assertTrue(all(valor == 200 for valor in LIMITES_MAXIMOS.values()))
            configuracion.guardar_limites({plataforma: 200 for plataforma in LIMITES_MAXIMOS})
            recuperada = ConfiguracionLocal(ruta)
            self.assertTrue(all(recuperada.limite(plataforma) == 200 for plataforma in LIMITES_MAXIMOS))

    def test_youtube_acepta_doscientos(self):
        fuente = Fuente("https://youtu.be/jNQXAC9IVRw", Plataforma.YOUTUBE, TipoOpinion.COMENTARIO)
        with patch("collectors.ConectorYouTube._recolectar_con_descargador", return_value="ok") as leer:
            self.assertEqual("ok", recolectar_comentarios(fuente, 200))
        self.assertEqual(200, leer.call_args.args[2])
