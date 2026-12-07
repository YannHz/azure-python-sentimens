import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from collectors.ConectorFacebookNavegador import ErrorImportacionFacebook, importar_comentarios
from storage.RepositorioSqlite import RepositorioSqlite


class PruebaFacebookNavegador(TestCase):
    def test_importa_ids_fechas_y_reabre_historial(self):
        with TemporaryDirectory() as temporal:
            base = Path(temporal)
            ruta_json = base / "comentarios.json"
            ruta_json.write_text(json.dumps({
                "url": "https://web.facebook.com/groups/123/permalink/456/",
                "comentarios": [
                    {"comment_id": "11", "autor": "Ana", "texto": "Suerte",
                     "fecha": "viernes, 4 de diciembre de 2026 a las 1:41\u202fpm"},
                    {"comment_id": "12", "autor": "Luis", "texto": "Suerte",
                     "fecha": "viernes, 4 de diciembre de 2026 a las 2:05\u202fpm"},
                ],
            }), encoding="utf-8")
            resultado = importar_comentarios(ruta_json)
            self.assertEqual(2, len(resultado.opiniones))
            self.assertEqual(["11", "12"], [opinion.identificador_externo for opinion in resultado.opiniones])
            self.assertEqual(13, resultado.opiniones[0].fecha_publicacion.hour)
            self.assertIsNotNone(resultado.opiniones[0].fecha_publicacion.tzinfo)

            repositorio = RepositorioSqlite(base / "historial.sqlite3")
            identificador = repositorio.guardar_recoleccion(resultado)
            recuperado = repositorio.obtener_recoleccion(identificador)
            self.assertEqual(resultado.opiniones, recuperado.opiniones)

    def test_rechaza_archivo_sin_comentarios(self):
        with TemporaryDirectory() as temporal:
            ruta_json = Path(temporal) / "comentarios.json"
            ruta_json.write_text(json.dumps({
                "url": "https://web.facebook.com/groups/123/permalink/456/",
                "comentarios": [],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ErrorImportacionFacebook, "no contiene comentarios"):
                importar_comentarios(ruta_json)
