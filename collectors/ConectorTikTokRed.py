from collections.abc import Callable
from datetime import datetime
from urllib.parse import urlsplit

from collectors.PrototipoTikTok import ErrorPrototipoTikTok, VerificacionTikTok, obtener_comentarios
from domain.Modelos import Fuente, Opinion, Plataforma, ResultadoRecoleccion


def recolectar_comentarios(
    fuente: Fuente, limite: int = 200,
    *, progreso: Callable[[str, int], None] | None = None,
) -> ResultadoRecoleccion:
    if fuente.plataforma != Plataforma.TIKTOK:
        raise ErrorPrototipoTikTok("Usa el enlace de un video de TikTok.")
    try:
        datos = obtener_comentarios(
            fuente.url, limite, interactivo=False, progreso=progreso, visible=False,
        )
    except VerificacionTikTok:
        if progreso:
            progreso("TikTok pide verificación. Resuélvela en Chrome; después continuaremos…", 0)
        datos = obtener_comentarios(
            fuente.url, limite, interactivo=False, progreso=progreso, visible=True,
        )
    if not datos:
        raise ErrorPrototipoTikTok("TikTok no mostró comentarios legibles; no se guardó una recolección vacía.")
    opiniones = []
    for comentario in datos:
        fecha = comentario.get("fecha")
        opiniones.append(Opinion(
            comentario["texto"], comentario["comment_id"],
            datetime.fromisoformat(fecha) if fecha else None,
        ))
    ruta = urlsplit(fuente.url).path
    video_id = ruta.rstrip("/").split("/")[-1]
    autor = ruta.split("/")[1].lstrip("@") if ruta.startswith("/@") else None
    return ResultadoRecoleccion(fuente, f"Video de TikTok {video_id}", autor, tuple(opiniones))
