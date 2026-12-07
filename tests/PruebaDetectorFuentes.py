from unittest import TestCase

from collectors.DetectorFuentes import (
    EnlaceInvalido,
    PlataformaDesconocida,
    detectar_fuente,
)
from domain.Modelos import Plataforma, TipoOpinion


class PruebaDetectorFuentes(TestCase):
    def test_reconoce_las_plataformas_admitidas(self):
        enlaces = {
            "https://youtu.be/abc": Plataforma.YOUTUBE,
            "https://m.facebook.com/pagina/posts/123": Plataforma.FACEBOOK,
            "https://x.com/usuario/status/123": Plataforma.X,
            "https://twitter.com/usuario/status/123": Plataforma.X,
            "https://vm.tiktok.com/abc": Plataforma.TIKTOK,
            "https://www.instagram.com/reel/abc/": Plataforma.INSTAGRAM,
            "https://store.steampowered.com/app/620/Portal_2/": Plataforma.STEAM,
        }
        for enlace, plataforma in enlaces.items():
            with self.subTest(enlace=enlace):
                fuente = detectar_fuente(enlace)
                self.assertEqual(fuente.plataforma, plataforma)
                tipo = TipoOpinion.RESENA if plataforma == Plataforma.STEAM else TipoOpinion.COMENTARIO
                self.assertEqual(fuente.tipo_opinion, tipo)

    def test_agrega_https_al_dominio_sin_esquema(self):
        fuente = detectar_fuente("  www.YouTube.com/watch?v=abc  ")
        self.assertEqual(fuente.url, "https://www.YouTube.com/watch?v=abc")

    def test_rechaza_dominios_parecidos(self):
        for enlace in (
            "https://youtube.com.ejemplo.org",
            "https://falsoyoutube.com",
            "https://threads.com.ejemplo.org",
            "https://www.threads.com/@usuario/post/abc",
            "https://www.threads.net/@usuario/post/abc",
            "https://soundcloud.com/artista/pista",
            "https://ejemplo.org/?url=https://youtube.com",
        ):
            with self.subTest(enlace=enlace):
                with self.assertRaises(PlataformaDesconocida):
                    detectar_fuente(enlace)

    def test_rechaza_entradas_invalidas(self):
        for enlace in (
            "",
            "solo texto",
            "https://",
            "ftp://youtube.com",
            "https://youtube.com@ejemplo.org",
            "https://youtube.com:99999",
            "https://you\ttube.com",
            "https://not..youtube.com",
        ):
            with self.subTest(enlace=enlace):
                with self.assertRaises(EnlaceInvalido):
                    detectar_fuente(enlace)
