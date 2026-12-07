import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from collectors.ConectorXNavegador import ErrorImportacionX, importar_respuestas
from storage.RepositorioSqlite import RepositorioSqlite


class PruebaXNavegador(TestCase):
    def test_importa_respuestas_sin_fecha_y_reabre_historial(self):
        with TemporaryDirectory() as temporal:
            base = Path(temporal)
            archivo = base / "respuestas.json"
            archivo.write_text(json.dumps({
                "url": "https://x.com/autor/status/100",
                "comentarios": [
                    {"comment_id": "101", "autor": "@ana", "texto": "Primera respuesta", "fecha": None},
                    {"comment_id": "102", "autor": "@luis", "texto": "Segunda respuesta", "fecha": None},
                ],
            }), encoding="utf-8")
            resultado = importar_respuestas(archivo)
            self.assertEqual(2, len(resultado.opiniones))
            self.assertIsNone(resultado.opiniones[0].fecha_publicacion)
            repositorio = RepositorioSqlite(base / "historial.sqlite3")
            identificador = repositorio.guardar_recoleccion(resultado)
            self.assertEqual(resultado.opiniones, repositorio.obtener_recoleccion(identificador).opiniones)

    def test_rechaza_post_original_como_respuesta(self):
        with TemporaryDirectory() as temporal:
            archivo = Path(temporal) / "respuestas.json"
            archivo.write_text(json.dumps({
                "url": "https://x.com/autor/status/100",
                "comentarios": [{"comment_id": "100", "autor": "@autor", "texto": "Post", "fecha": None}],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ErrorImportacionX, "publicación original"):
                importar_respuestas(archivo)
