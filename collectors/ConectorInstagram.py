from urllib.parse import urlsplit

import requests

from collectors.ApiSocial import consultar_json, crear_opinion, obtener_token, paginas_meta
from domain.Modelos import Fuente, Plataforma, ResultadoRecoleccion


URL_API = "https://graph.instagram.com/v27.0"


class ErrorRecoleccionInstagram(RuntimeError):
    pass


def identificar_codigo(fuente: Fuente) -> str:
    partes = urlsplit(fuente.url)
    segmentos = [segmento for segmento in partes.path.split("/") if segmento]
    if (fuente.plataforma != Plataforma.INSTAGRAM or partes.scheme != "https"
            or partes.hostname not in {"instagram.com", "www.instagram.com"}
            or len(segmentos) < 2 or segmentos[0] not in {"p", "reel", "tv"}
            or not segmentos[1].replace("-", "").replace("_", "").isalnum()):
        raise ErrorRecoleccionInstagram("Usa el enlace HTTPS de una publicación o reel de Instagram.")
    return segmentos[1]


def recolectar_comentarios(
    fuente: Fuente, limite: int = 20, *, sesion: requests.Session | None = None,
) -> ResultadoRecoleccion:
    codigo = identificar_codigo(fuente)
    if not 1 <= limite <= 100:
        raise ErrorRecoleccionInstagram("El límite debe estar entre 1 y 100.")
    token = obtener_token("INSTAGRAM_ACCESS_TOKEN", ErrorRecoleccionInstagram)
    if sesion is None:
        with requests.Session() as nueva_sesion:
            return _recolectar(fuente, limite, codigo, token, nueva_sesion)
    return _recolectar(fuente, limite, codigo, token, sesion)


def _recolectar(fuente, limite, codigo, token, sesion):
    perfil = consultar_json(
        sesion, f"{URL_API}/me", token, {"fields": "user_id,username"},
        ErrorRecoleccionInstagram, "Instagram",
    )
    if isinstance(perfil.get("data"), list) and perfil["data"]:
        perfil = perfil["data"][0]
    usuario = perfil.get("user_id")
    if not usuario:
        raise ErrorRecoleccionInstagram("Instagram no devolvió el ID de la cuenta profesional autorizada.")
    publicacion = None
    for pagina in paginas_meta(
        sesion, f"{URL_API}/{usuario}/media", token,
        {"fields": "id,permalink,caption", "limit": 50},
        ErrorRecoleccionInstagram, "Instagram", max_paginas=20,
    ):
        publicacion = next((elemento for elemento in pagina
                            if codigo in urlsplit(elemento.get("permalink") or "").path.split("/")), None)
        if publicacion:
            break
    if not publicacion:
        raise ErrorRecoleccionInstagram(
            "La publicación no aparece entre los medios de la cuenta profesional autorizada."
        )
    identificador = publicacion.get("id")
    if not identificador:
        raise ErrorRecoleccionInstagram("Instagram devolvió una publicación sin identificador.")
    opiniones = {}
    for pagina in paginas_meta(
        sesion, f"{URL_API}/{identificador}/comments", token,
        {"fields": "id,text,timestamp", "limit": min(50, limite)},
        ErrorRecoleccionInstagram, "Instagram",
    ):
        for comentario in pagina:
            opinion = crear_opinion(comentario, "text", "timestamp")
            if opinion:
                opiniones.setdefault(opinion.identificador_externo or opinion.texto, opinion)
            if len(opiniones) >= limite:
                break
        if len(opiniones) >= limite:
            break
    if not opiniones:
        raise ErrorRecoleccionInstagram("Instagram no devolvió comentarios principales accesibles para este medio.")
    return ResultadoRecoleccion(
        fuente, (publicacion.get("caption") or "Publicación de Instagram")[:120],
        perfil.get("username"), tuple(opiniones.values()),
    )
