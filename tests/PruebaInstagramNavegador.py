import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from collectors.ConectorInstagramNavegador import ErrorImportacionInstagram, importar_comentarios
from storage.RepositorioSqlite import RepositorioSqlite


class PruebaInstagramNavegador(TestCase):
    def test_importa_fechas_utc_y_reabre_historial(self):
        with TemporaryDirectory() as temporal:
            base = Path(temporal)
            archivo = base / "comentarios.json"
            archivo.write_text(json.dumps({
                "url": "https://www.instagram.com/reels/ABC123/",
                "comentarios": [
                    {"comment_id": "101", "autor": "ana", "texto": "Qué bien",
                     "fecha": "2026-11-04T05:11:54.000Z"},
                    {"comment_id": "102", "autor": "luis", "texto": "Qué bien",
                     "fecha": "2026-11-04T18:11:47.000Z"},
                ],
            }), encoding="utf-8")
            resultado = importar_comentarios(archivo)
            self.assertEqual(2, len(resultado.opiniones))
            self.assertEqual(["101", "102"], [opinion.identificador_externo for opinion in resultado.opiniones])
            self.assertEqual(5, resultado.opiniones[0].fecha_publicacion.hour)
            repositorio = RepositorioSqlite(base / "historial.sqlite3")
            identificador = repositorio.guardar_recoleccion(resultado)
            self.assertEqual(resultado.opiniones, repositorio.obtener_recoleccion(identificador).opiniones)

    def test_rechaza_archivo_vacio(self):
        with TemporaryDirectory() as temporal:
            archivo = Path(temporal) / "comentarios.json"
            archivo.write_text(json.dumps({
                "url": "https://www.instagram.com/p/ABC123/", "comentarios": [],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ErrorImportacionInstagram, "no contiene comentarios"):
                importar_comentarios(archivo)
