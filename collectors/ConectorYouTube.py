from re import fullmatch
from urllib.parse import parse_qs, urlsplit
from collections.abc import Callable
from datetime import datetime, timezone

import requests

from domain.Modelos import Fuente, Opinion, Plataforma, ResultadoRecoleccion
from collectors.Navegador import abrir_navegador


SELECTOR_COMENTARIOS = "ytd-comment-thread-renderer #content-text"


class ErrorRecoleccionYouTube(RuntimeError):
    pass


def obtener_id_video(fuente: Fuente) -> str:
    partes = urlsplit(fuente.url)
    dominio = (partes.hostname or "").removesuffix(".")
    segmentos = partes.path.strip("/").split("/")
    identificador = ""
    if fuente.plataforma == Plataforma.YOUTUBE:
        if dominio in {"youtu.be", "www.youtu.be"} and len(segmentos) == 1:
            identificador = segmentos[0]
        elif dominio in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
            if segmentos == ["watch"]:
                identificador = parse_qs(partes.query).get("v", [""])[0]
            elif len(segmentos) == 2 and segmentos[0] in {"shorts", "live", "embed"}:
                identificador = segmentos[1]
    if not fullmatch(r"[a-zA-Z0-9_-]{11}", identificador):
        raise ErrorRecoleccionYouTube("Usa un enlace válido de un video de YouTube.")
    return identificador


def recolectar_comentarios(
    fuente: Fuente, limite: int = 200,
    *, progreso: Callable[[str, int], None] | None = None,
) -> ResultadoRecoleccion:
    identificador = obtener_id_video(fuente)
    if not 1 <= limite <= 200:
        raise ErrorRecoleccionYouTube("El límite debe estar entre 1 y 200.")

    try:
        return _recolectar_con_descargador(fuente, identificador, limite, progreso)
    except (ImportError, RuntimeError, ValueError, KeyError, requests.RequestException):
        if progreso:
            progreso("Reintentando la lectura de YouTube en el navegador…", 0)
        return _recolectar_con_navegador(fuente, identificador, limite, progreso)


def _recolectar_con_descargador(
    fuente: Fuente, identificador: str, limite: int,
    progreso: Callable[[str, int], None] | None,
) -> ResultadoRecoleccion:
    from youtube_comment_downloader import YoutubeCommentDownloader, SORT_BY_RECENT

    if progreso:
        progreso("Leyendo comentarios principales de YouTube…", 0)
    opiniones = []
    vistos = set()
    url_video = f"https://www.youtube.com/watch?v={identificador}"
    for dato in YoutubeCommentDownloader().get_comments_from_url(url_video, sort_by=SORT_BY_RECENT):
        if dato.get("reply"):
            continue
        texto = str(dato.get("text") or "").strip()
        cid = str(dato.get("cid") or "").strip()
        if not texto or not cid or cid in vistos:
            continue
        vistos.add(cid)
        fecha_original = dato.get("time_parsed")
        fecha = None
        if isinstance(fecha_original, (int, float)):
            try:
                fecha = datetime.fromtimestamp(fecha_original, timezone.utc)
            except (OverflowError, OSError, ValueError):
                pass
        opiniones.append(Opinion(texto, cid, fecha))
        if progreso:
            progreso("Leyendo comentarios principales de YouTube…", len(opiniones))
        if len(opiniones) >= limite:
            break

    if not opiniones:
        raise ErrorRecoleccionYouTube("YouTube no devolvió comentarios principales accesibles.")

    titulo = f"Video de YouTube {identificador}"
    canal = None
    try:
        respuesta = requests.get(
            "https://www.youtube.com/oembed",
            params={"url": url_video, "format": "json"}, timeout=10,
        )
        if respuesta.ok:
            metadatos = respuesta.json()
            titulo = metadatos.get("title") or titulo
            canal = metadatos.get("author_name")
    except (requests.RequestException, ValueError):
        pass
    if progreso:
        progreso("Comentarios principales de YouTube listos para guardar.", len(opiniones))
    return ResultadoRecoleccion(fuente, titulo, canal, tuple(opiniones))


def _recolectar_con_navegador(
    fuente: Fuente, identificador: str, limite: int,
    progreso: Callable[[str, int], None] | None,
) -> ResultadoRecoleccion:

    try:
        from playwright.sync_api import Error, TimeoutError, sync_playwright
    except ImportError as error:
        raise ErrorRecoleccionYouTube("Instala Playwright y Chromium o Chrome en el entorno del proyecto.") from error

    try:
        with sync_playwright() as motor, abrir_navegador(motor) as navegador:
            if progreso:
                progreso("Abriendo el video de YouTube…", 0)
            pagina = navegador.new_page(locale="en-US")
            respuesta = pagina.goto(
                f"https://www.youtube.com/watch?v={identificador}",
                wait_until="domcontentloaded", timeout=25_000,
            )
            if respuesta is None or not respuesta.ok:
                raise ErrorRecoleccionYouTube("YouTube no permitió abrir el video.")
            if (urlsplit(pagina.url).hostname or "") != "www.youtube.com":
                raise ErrorRecoleccionYouTube("YouTube redirigió el enlace fuera de la página del video.")

            elementos = pagina.locator(SELECTOR_COMENTARIOS)
            if progreso:
                progreso("Buscando comentarios principales…", 0)
            for _ in range(10):
                if elementos.count():
                    break
                pagina.evaluate("window.scrollBy(0, 950)")
                try:
                    elementos.first.wait_for(state="visible", timeout=1_200)
                except TimeoutError:
                    continue

            if not elementos.count():
                raise ErrorRecoleccionYouTube(
                    "No hay comentarios visibles en la sesión pública. "
                    "El video puede tenerlos deshabilitados o exigir iniciar sesión."
                )

            intentos_sin_nuevos = 0
            for _ in range(40):
                cantidad = elementos.count()
                if progreso:
                    progreso("Cargando comentarios de YouTube…", min(cantidad, limite))
                if cantidad >= limite:
                    break
                elementos.last.scroll_into_view_if_needed(timeout=3_000)
                pagina.evaluate("window.scrollBy(0, 900)")
                try:
                    pagina.wait_for_function(
                        "([selector, cantidad]) => document.querySelectorAll(selector).length > cantidad",
                        arg=[SELECTOR_COMENTARIOS, cantidad], timeout=2_500,
                    )
                    intentos_sin_nuevos = 0
                except TimeoutError:
                    intentos_sin_nuevos += 1
                    if intentos_sin_nuevos >= 6:
                        break

            datos = elementos.evaluate_all("""elementos => elementos.map(elemento => {
                const hilo = elemento.closest('ytd-comment-thread-renderer');
                const enlace = hilo.querySelector('a[href*="lc="]');
                return {texto: elemento.innerText.trim(),
                        enlace: enlace ? enlace.href : null};
            })""")
            opiniones = []
            vistos = set()
            for dato in datos:
                if not dato["texto"]:
                    continue
                enlace = dato["enlace"]
                id_comentario = parse_qs(urlsplit(enlace).query).get("lc", [None])[0] if enlace else None
                if id_comentario is not None:
                    if id_comentario in vistos:
                        continue
                    vistos.add(id_comentario)
                opiniones.append(Opinion(dato["texto"], id_comentario))
                if len(opiniones) == limite:
                    break

            if not opiniones:
                raise ErrorRecoleccionYouTube("La página no mostró comentarios con texto.")
            if progreso:
                progreso("Comentarios principales de YouTube listos para guardar.", len(opiniones))
            titulo = pagina.locator('meta[property="og:title"]').first
            canal = pagina.locator("#owner ytd-channel-name a").first
            return ResultadoRecoleccion(
                fuente,
                (titulo.get_attribute("content") if titulo.count() else None) or pagina.title(),
                canal.inner_text().strip() if canal.count() else None,
                tuple(opiniones),
            )
    except Error as error:
        raise ErrorRecoleccionYouTube(
            "No se pudo completar la lectura de YouTube con el navegador."
        ) from error
