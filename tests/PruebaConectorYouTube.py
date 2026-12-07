from unittest import TestCase
from unittest.mock import patch

from collectors.ConectorYouTube import recolectar_comentarios
from domain.Modelos import Fuente, Plataforma, TipoOpinion


class PruebaConectorYouTube(TestCase):
    def test_guarda_solo_comentarios_directos_y_deduplica(self):
        fuente = Fuente(
            "https://youtu.be/UP2g330Nj14", Plataforma.YOUTUBE, TipoOpinion.COMENTARIO,
        )
        datos = [
            {"cid": "a", "text": "Principal A", "reply": False, "time_parsed": 1700000000},
            {"cid": "a.1", "text": "Respuesta", "reply": True},
            {"cid": "a", "text": "Principal A", "reply": False},
            {"cid": "b", "text": "Principal B", "reply": False},
        ]
        with patch("collectors.ConectorYouTube._recolectar_con_navegador") as navegador, \
             patch("youtube_comment_downloader.YoutubeCommentDownloader.get_comments_from_url",
                   return_value=iter(datos)), \
             patch("collectors.ConectorYouTube.requests.get") as metadatos:
            metadatos.return_value.ok = True
            metadatos.return_value.json.return_value = {
                "title": "Video", "author_name": "Canal",
            }
            resultado = recolectar_comentarios(fuente, 10)
        navegador.assert_not_called()
        self.assertEqual(["a", "b"], [op.identificador_externo for op in resultado.opiniones])
        self.assertEqual("Video", resultado.titulo)
        self.assertEqual("Canal", resultado.autor)
        self.assertIsNotNone(resultado.opiniones[0].fecha_publicacion.tzinfo)

    def test_recurre_a_navegador_si_falla_descargador(self):
        fuente = Fuente(
            "https://youtu.be/UP2g330Nj14", Plataforma.YOUTUBE, TipoOpinion.COMENTARIO,
        )
        with patch("collectors.ConectorYouTube._recolectar_con_descargador",
                   side_effect=RuntimeError("falló")), \
             patch("collectors.ConectorYouTube._recolectar_con_navegador") as navegador:
            recolectar_comentarios(fuente, 7)
        navegador.assert_called_once()
