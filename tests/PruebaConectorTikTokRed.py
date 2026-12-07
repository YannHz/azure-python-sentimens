from unittest import TestCase
from unittest.mock import patch

from collectors.ConectorTikTokRed import recolectar_comentarios
from collectors.PrototipoTikTok import VerificacionTikTok
from domain.Modelos import Fuente, Plataforma, TipoOpinion


class PruebaConectorTikTokRed(TestCase):
    def test_convierte_respuesta_real_a_modelo_reutilizable(self):
        fuente = Fuente(
            "https://www.tiktok.com/@scout2015/video/6718335390845095173",
            Plataforma.TIKTOK, TipoOpinion.COMENTARIO,
        )
        with patch("collectors.ConectorTikTokRed.obtener_comentarios", return_value=[{
            "comment_id": "123", "texto": "Buen video", "fecha": "2026-12-05T01:00:00+00:00",
        }]) as obtener:
            resultado = recolectar_comentarios(fuente, 50)
        obtener.assert_called_once()
        self.assertEqual("123", resultado.opiniones[0].identificador_externo)
        self.assertEqual("scout2015", resultado.autor)
        self.assertIsNotNone(resultado.opiniones[0].fecha_publicacion.tzinfo)

    def test_reabre_chrome_visible_si_tiktok_pide_verificacion(self):
        fuente = Fuente(
            "https://www.tiktok.com/@usuario/video/123",
            Plataforma.TIKTOK, TipoOpinion.COMENTARIO,
        )
        comentario = {"comment_id": "2", "texto": "Respuesta", "fecha": None}
        with patch("collectors.ConectorTikTokRed.obtener_comentarios",
                   side_effect=[VerificacionTikTok("verificación"), [comentario]]) as obtener:
            resultado = recolectar_comentarios(fuente, 100)
        self.assertEqual(2, obtener.call_count)
        self.assertFalse(obtener.call_args_list[0].kwargs["visible"])
        self.assertTrue(obtener.call_args_list[1].kwargs["visible"])
        self.assertEqual("2", resultado.opiniones[0].identificador_externo)
