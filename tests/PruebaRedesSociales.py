from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import Mock, patch

from collectors.ConectorFacebook import ErrorRecoleccionFacebook, recolectar_comentarios as facebook
from collectors.ConectorInstagram import ErrorRecoleccionInstagram, recolectar_comentarios as instagram
from collectors.DetectorFuentes import detectar_fuente


def respuesta(datos):
    resultado = Mock()
    resultado.status_code = 200
    resultado.json.return_value = datos
    return resultado


class PruebaRedesSociales(TestCase):
    def test_facebook_lee_comentarios_de_publicacion_de_pagina(self):
        fuente = detectar_fuente("https://www.facebook.com/pagina/posts/456")
        sesion = Mock()
        sesion.get.side_effect = [
            respuesta({"id": "123"}),
            respuesta({"id": "123_456", "message": "Publicación", "from": {"name": "Página"}}),
            respuesta({"data": [{"id": "c1", "message": "Me gusta", "created_time": "2026-12-01T12:00:00+0000"}]}),
        ]
        with patch("collectors.ConectorFacebook.obtener_token", return_value="token-de-prueba"):
            resultado = facebook(fuente, sesion=sesion)
        self.assertEqual(resultado.autor, "Página")
        self.assertEqual(resultado.opiniones[0].identificador_externo, "c1")
        self.assertEqual(resultado.opiniones[0].fecha_publicacion, datetime(2026, 12, 1, 12, tzinfo=timezone.utc))
        self.assertEqual(sesion.get.call_args_list[2].args[0], "https://graph.facebook.com/v27.0/123_456/comments")

    def test_instagram_busca_media_de_cuenta_autorizada(self):
        fuente = detectar_fuente("https://www.instagram.com/reel/ABC_123/")
        sesion = Mock()
        sesion.get.side_effect = [
            respuesta({"data": [{"user_id": "42", "username": "autor"}]}),
            respuesta({"data": [{"id": "99", "permalink": fuente.url, "caption": "Mi video"}]}),
            respuesta({"data": [{"id": "c2", "text": "Buen video", "timestamp": "2026-12-02T10:00:00Z"}]}),
        ]
        with patch("collectors.ConectorInstagram.obtener_token", return_value="token-de-prueba"):
            resultado = instagram(fuente, sesion=sesion)
        self.assertEqual(resultado.titulo, "Mi video")
        self.assertEqual(resultado.opiniones[0].texto, "Buen video")
        self.assertEqual(sesion.get.call_args_list[2].args[0], "https://graph.instagram.com/v27.0/99/comments")

    def test_falta_de_comentarios_no_produce_recoleccion(self):
        fuente = detectar_fuente("https://www.facebook.com/permalink.php?story_fbid=456&id=123")
        sesion = Mock()
        sesion.get.side_effect = [respuesta({"id": "123_456"}), respuesta({"data": []})]
        with patch("collectors.ConectorFacebook.obtener_token", return_value="token-de-prueba"):
            with self.assertRaisesRegex(ErrorRecoleccionFacebook, "no devolvió comentarios"):
                facebook(fuente, sesion=sesion)

    def test_enlace_corto_de_grupo_informa_su_limite_sin_pedir_token(self):
        fuente = detectar_fuente("https://web.facebook.com/share/p/1APX7uNw2p/")
        sesion = Mock()
        redireccion = Mock(status_code=302)
        redireccion.headers = {"Location": "https://web.facebook.com/groups/1497902218311845/permalink/1893433798758683/"}
        sesion.get.return_value = redireccion
        with patch("collectors.ConectorFacebook.obtener_token") as obtener_token:
            with self.assertRaisesRegex(ErrorRecoleccionFacebook, "grupo de Facebook"):
                facebook(fuente, sesion=sesion)
        obtener_token.assert_not_called()
        self.assertFalse(sesion.get.call_args.kwargs["allow_redirects"])

    def test_enlace_corto_de_pagina_se_resuelve_antes_de_consultar_api(self):
        fuente = detectar_fuente("https://web.facebook.com/share/p/ABC123/")
        sesion = Mock()
        redireccion = Mock(status_code=302)
        redireccion.headers = {"Location": "https://www.facebook.com/permalink.php?story_fbid=456&id=123"}
        sesion.get.side_effect = [
            redireccion,
            respuesta({"id": "123_456", "message": "Publicación"}),
            respuesta({"data": [{"id": "c4", "message": "Hola"}]}),
        ]
        with patch("collectors.ConectorFacebook.obtener_token", return_value="token-de-prueba"):
            resultado = facebook(fuente, sesion=sesion)
        self.assertEqual(resultado.opiniones[0].texto, "Hola")
        self.assertEqual(sesion.get.call_args_list[1].args[0], "https://graph.facebook.com/v27.0/123_456")

    def test_rechaza_enlaces_sin_publicacion(self):
        with self.assertRaises(ErrorRecoleccionFacebook):
            facebook(detectar_fuente("https://www.facebook.com/pagina"))
        with self.assertRaises(ErrorRecoleccionInstagram):
            instagram(detectar_fuente("https://www.instagram.com/autor/"))
