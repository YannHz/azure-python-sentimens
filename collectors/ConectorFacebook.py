from urllib.parse import parse_qs, urljoin, urlsplit

import requests

from collectors.ApiSocial import consultar_json, crear_opinion, obtener_token, paginas_meta
from domain.Modelos import Fuente, Plataforma, ResultadoRecoleccion


URL_API = "https://graph.facebook.com/v27.0"
DOMINIOS = {"facebook.com", "www.facebook.com", "m.facebook.com", "web.facebook.com"}


class ErrorRecoleccionFacebook(RuntimeError):
    pass


def identificar_publicacion(fuente: Fuente) -> tuple[str, str | None]:
    partes = urlsplit(fuente.url)
    segmentos = [segmento for segmento in partes.path.split("/") if segmento]
    if (fuente.plataforma != Plataforma.FACEBOOK or partes.scheme != "https"
            or partes.hostname not in DOMINIOS):
        raise ErrorRecoleccionFacebook("Usa un enlace HTTPS de una publicación de Facebook.")
    if len(segmentos) >= 3 and segmentos[0] == "groups" and segmentos[2] == "permalink":
        raise ErrorRecoleccionFacebook(
            "El enlace apunta a una publicación de un grupo de Facebook. "
            "El conector actual solo lee publicaciones de Páginas con acceso autorizado."
        )
    if partes.path == "/permalink.php":
        valores = parse_qs(partes.query)
        publicacion = valores.get("story_fbid", [""])[0]
        pagina = valores.get("id", [""])[0]
        if publicacion.isdigit() and pagina.isdigit():
            return f"{pagina}_{publicacion}", None
    if len(segmentos) >= 3 and segmentos[1] == "posts" and segmentos[2].isdigit():
        return segmentos[2], segmentos[0]
    if len(segmentos) >= 2 and segmentos[0] in {"reel", "videos"} and segmentos[1].isdigit():
        return segmentos[1], None
    raise ErrorRecoleccionFacebook(
        "Usa una publicación de Página con /PAGINA/posts/ID o permalink.php?story_fbid=ID&id=PAGINA_ID."
    )


def resolver_enlace_corto(fuente: Fuente, sesion: requests.Session) -> Fuente:
    partes = urlsplit(fuente.url)
    segmentos = [segmento for segmento in partes.path.split("/") if segmento]
    if len(segmentos) < 3 or segmentos[:2] != ["share", "p"]:
        return fuente
    url = fuente.url
    vistos = set()
    for _ in range(4):
        destino = urlsplit(url)
        if destino.scheme != "https" or destino.hostname not in DOMINIOS:
            raise ErrorRecoleccionFacebook("Facebook redirigió el enlace fuera de sus dominios admitidos.")
        if url in vistos:
            break
        vistos.add(url)
        try:
            respuesta = sesion.get(
                url, headers={"User-Agent": "Mozilla/5.0"},
                timeout=15, allow_redirects=False,
            )
        except requests.RequestException as causa:
            raise ErrorRecoleccionFacebook("No se pudo resolver el enlace corto de Facebook.") from causa
        if respuesta.status_code not in {301, 302, 303, 307, 308}:
            break
        ubicacion = respuesta.headers.get("Location")
        if not ubicacion:
            break
        url = urljoin(url, ubicacion)
        destino = urlsplit(url)
        if destino.scheme != "https" or destino.hostname not in DOMINIOS:
            raise ErrorRecoleccionFacebook("Facebook redirigió el enlace fuera de sus dominios admitidos.")
        segmentos = [segmento for segmento in destino.path.split("/") if segmento]
        if segmentos and segmentos[0] != "share":
            return Fuente(url, fuente.plataforma, fuente.tipo_opinion)
    raise ErrorRecoleccionFacebook(
        "El enlace corto no reveló una publicación accesible. Ábrelo en Facebook y copia la URL completa."
    )


def recolectar_comentarios(
    fuente: Fuente, limite: int = 20, *, sesion: requests.Session | None = None,
) -> ResultadoRecoleccion:
    if not 1 <= limite <= 100:
        raise ErrorRecoleccionFacebook("El límite debe estar entre 1 y 100.")
    if sesion is None:
        with requests.Session() as nueva_sesion:
            return _preparar(fuente, limite, nueva_sesion)
    return _preparar(fuente, limite, sesion)


def _preparar(fuente, limite, sesion):
    destino = resolver_enlace_corto(fuente, sesion)
    identificador, pagina = identificar_publicacion(destino)
    token = obtener_token("FACEBOOK_PAGE_ACCESS_TOKEN", ErrorRecoleccionFacebook)
    return _recolectar(fuente, limite, identificador, pagina, token, sesion)


def _recolectar(fuente, limite, identificador, pagina, token, sesion):
    if pagina:
        if pagina.isdigit():
            pagina_id = pagina
        else:
            datos_pagina = consultar_json(
                sesion, f"{URL_API}/{pagina}", token, {"fields": "id"},
                ErrorRecoleccionFacebook, "Facebook",
            )
            pagina_id = str(datos_pagina.get("id") or "")
            if not pagina_id.isdigit():
                raise ErrorRecoleccionFacebook("No se pudo resolver el ID de la Página de Facebook.")
        identificador = f"{pagina_id}_{identificador}"
    datos_post = consultar_json(
        sesion, f"{URL_API}/{identificador}", token,
        {"fields": "id,message,story,from"}, ErrorRecoleccionFacebook, "Facebook",
    )
    opiniones = {}
    for pagina_comentarios in paginas_meta(
        sesion, f"{URL_API}/{identificador}/comments", token,
        {"fields": "id,message,created_time", "limit": min(100, limite), "filter": "stream"},
        ErrorRecoleccionFacebook, "Facebook",
    ):
        for comentario in pagina_comentarios:
            opinion = crear_opinion(comentario, "message", "created_time")
            if opinion:
                opiniones.setdefault(opinion.identificador_externo or opinion.texto, opinion)
            if len(opiniones) >= limite:
                break
        if len(opiniones) >= limite:
            break
    if not opiniones:
        raise ErrorRecoleccionFacebook(
            "Facebook no devolvió comentarios accesibles. Revisa el permiso de lectura de la Página y del post."
        )
    autor = datos_post.get("from") or {}
    return ResultadoRecoleccion(
        fuente, (datos_post.get("message") or datos_post.get("story") or "Publicación de Facebook")[:120],
        autor.get("name") if isinstance(autor, dict) else None,
        tuple(opiniones.values()),
    )
