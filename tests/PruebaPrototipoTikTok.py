from unittest import TestCase

from collectors.PrototipoTikTok import extraer_comentarios, transformar_comentario


class PruebaPrototipoTikTok(TestCase):
    def test_mapea_respuesta_con_fecha_utc(self):
        comentario = transformar_comentario({
            "cid": "123", "text": "Buen video", "user": {"nickname": "Ana"},
            "digg_count": 5, "create_time": 1700000000,
        })
        self.assertEqual("123", comentario["comment_id"])
        self.assertEqual("Ana", comentario["autor"])
        self.assertEqual(5, comentario["likes"])
        self.assertTrue(comentario["fecha"].endswith("+00:00"))

    def test_descarta_comentario_sin_texto(self):
        self.assertIsNone(transformar_comentario({"cid": "123", "text": " "}))

    def test_excluye_respuestas_anidadas(self):
        comentarios = extraer_comentarios([{
            "cid": "1", "text": "Principal", "reply_comment": [
                {"cid": "2", "text": "Respuesta", "user": {"nickname": "B"}},
            ],
        }])
        self.assertEqual(["1"], [c["comment_id"] for c in comentarios])
